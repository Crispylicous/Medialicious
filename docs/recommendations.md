# Recommendations: your network and watching from elsewhere

Nothing here is required. After the install the server can be reached from your home network and your own Tailscale network only, which is
a good starting point. This page is for going a step further.

**In short**
1. Give the media server its own machine or VM.
2. Use Tailscale to watch away from home. Don't open ports on your router.
3. If your router can do VLANs, put the server in its own network and allow only what is needed.

## Watching away from home

| Way | Good for | Keep in mind |
|---|---|---|
| **Tailscale** (recommended, built in) | You, family, a few friends | Each device needs the Tailscale app |
| **Your router's own VPN** (WireGuard) | People who already use one | You set it up yourself, and need a reachable home address |
| **Opening a port to the internet** | We advise against it | Anyone in the world can try to get in |

### Tailscale
- **Set it up:** say yes to Tailscale during the install, or run the install command again later. Turn on MagicDNS and HTTPS Certificates
  first, see [First-time setup](first-time-setup.md#2-get-your-accounts-ready).
- **On phones, tablets and laptops:** install the Tailscale app, sign in, and open `https://<your server>.ts.net` in the Jellyfin app.
- **On TVs:** Apple TV and Android TV devices have a Tailscale app. Other TVs, such as Samsung and LG, don't. There a small
  streaming stick or box that can run Tailscale is the easiest way.
- **For friends and family:** in the [Tailscale admin console](https://login.tailscale.com/admin/machines) choose **Share** on this server. They use their own
  free account and see only this one machine, not the rest of your network. Give them a Jellyfin login too, without admin rights.
- **Limit what they can open.** This server also has pages for managing it. In the console's **Access controls** you can let people you share with
  reach only watching (443) and asking (8443). Add this rule, and check that no other rule gives them more:
  `{"src": ["autogroup:shared"], "dst": ["*"], "ip": ["443", "8443"]}` (under `grants`).
- **Turn on two-step login** for the account you use for Tailscale. Whoever gets into that account gets into your network.
- **It's slow?** Tailscale may be going through a relay. `tailscale status` on the server shows `direct` or `relay` for each device.

### Why not just open a port?
Automated scanners quickly find open ports, and try passwords and known bugs around the clock. These apps are made for home use, and
one bug in one of them would be enough. Never open the pages for Sonarr, Radarr, Prowlarr, the download apps, the control page or
Claude: whoever gets into those controls your server. If you put Jellyfin on the internet anyway, open only that one, behind a reverse proxy with
HTTPS, with long passwords for every user, and keep it updated.

## Its own network (VLAN)
A VLAN is a separate network on the same cables. If the media server ever gets broken into, your computers, cameras and NAS stay out of its reach.
You need a router and switch that support VLANs, such as OPNsense, pfSense, UniFi, Omada or MikroTik. No VLANs? A separate machine or VM
already helps a lot; you can skip this part.

### Set it up
1. On the router, make a new network, for example *Servers*, VLAN 30, addresses `192.168.30.0/24`, with DHCP on.
2. Put the server in it: set its switch port to that VLAN. On Proxmox, make sure the bridge is **VLAN aware** (node > **Network** > `vmbr0`), then set the
   VLAN tag on the VM's network card, or answer the VLAN question of the [Proxmox command](proxmox.md).
3. Reserve a fixed address for the server.
4. Add the firewall rules below, then check that everything still works.

### Firewall rules
**From your home network to the server** (allow these, block the rest):

| Who | Port | For |
|---|---|---|
| Everyone at home, TVs too | TCP 8096 | Watching (Jellyfin) |
| Everyone at home | TCP 5055 | Asking for movies and shows (Seerr) |
| Only your own computer | TCP 22, 3002, 3003, 3004 | Managing: SSH, status, control page, Claude |
| Only your own computer | TCP 6767, 7878, 8080, 8081, 8989, 9696 | Bazarr, Radarr, qBittorrent, SABnzbd, Sonarr, Prowlarr |

**From the server to elsewhere**, in this order:

| Rule | To | Why |
|---|---|---|
| Allow | Your router, port 53 (TCP and UDP) | Looking up names |
| Allow, only if you use a NAS | The NAS, port 2049 (NFS) or 445 (SMB) | Your movies |
| **Block** | All your other home networks, and the router's own login page | This is the point of the VLAN |
| Allow | The internet | Downloads, the VPN, Tailscale, artwork and updates |

You don't need to open anything from the internet to the server, not for the VPN and not for Tailscale.

### Good to know
- **The Jellyfin app doesn't find the server by itself** in another VLAN. Type the address: `http://<server address>:8096`.
- **Casting** (Chromecast, AirPlay, DLNA) often needs extra settings between VLANs, usually called *mDNS* or *Bonjour* forwarding.
- **`ufw` on the server isn't enough.** Docker opens its ports past it. Make these rules on your router.
- **Did the address change?** Restart the server after moving it, and use the new address in your apps. Tailscale addresses stay the same.

### Check it
- From your computer: Jellyfin and Seerr open.
- From the server, a home device should **not** answer. Use the address of one that has a web page, such as a printer or your NAS:
  `curl -m 5 http://<that address>` should time out.
- On the server, `sudo python3 /srv/media/installer/lib/selftest.py` still passes.

## A few more habits
- **Keep it updated:** the system installs its own security fixes. Install new versions of the media server with `sudo media-update`, and restart it about once a month.
- **Back up** `/srv/media` without the media folder. Movies can be downloaded again, your settings can't.
- **One login per person,** and only you as admin.
- **Give the server only the NAS folder it needs,** with its own NAS user, not your whole NAS.
