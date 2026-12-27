# Medialicious

**Your own private streaming server, set up with one command.** Ask for a movie or show on your phone, and it appears
in your own library, ready to watch on your TV.

![The movie library in Jellyfin](images/library.jpg)

- **Watch** on TVs, phones and computers with Jellyfin.
- **Ask** for movies and shows in Seerr. Sonarr, Radarr and Prowlarr find and download them, behind your VPN.
- **Watch away from home** through Tailscale, without opening your network to the internet.
- **Get a phone alert when something breaks**, and see everything on one status page.
- **Optional AI helper:** Claude can finish the setup with you and look after the server.

You need a machine or VM with a fresh Debian or Ubuntu. Paste this there:

```
sudo bash -c "$(curl -fsSL https://github.com/Crispylicous/Medialicious/releases/latest/download/install.sh)"
```

**On Proxmox?** Paste this in the Proxmox shell instead. It creates a VM and installs everything inside it ([how it works](docs/proxmox.md)):
```
bash -c "$(curl -fsSL https://github.com/Crispylicous/Medialicious/releases/latest/download/proxmox.sh)"
```

**Only have a Windows 11 PC?** There is a beta for that. Paste this in Terminal ([what to expect](docs/windows.md)):
```powershell
irm https://github.com/Crispylicous/Medialicious/releases/latest/download/windows.ps1 | iex
```

## Guides
| | |
|---|---|
| **[First-time setup, step by step](docs/first-time-setup.md)** | Start here: from an empty machine to watching on your TV |
| [Install on Proxmox](docs/proxmox.md) | One command that makes the VM too; disks and backups afterwards |
| [Install on a Windows 11 PC (beta)](docs/windows.md) | Use the PC you already have; what it can and can't do there |
| [Finish the setup yourself](docs/finish-setup.md) | The last 10 minutes: alerts, where to search, family logins |
| [Connect Claude](docs/connect-claude.md) | The AI helper on your server (paid Claude plan or API key) |
| [Is Claude safe to use here?](docs/claude-safety.md) | What it can reach, what stops it, and the risks |
| [Use the free Claude plan](docs/claude-free.md) | Get help from Claude without paying |
| [Recommendations](docs/recommendations.md) | Watching away from home safely, and giving the server its own network (VLAN) |
| [Questions and answers](docs/faq.md) | Watching, asking for movies, alerts, disk space |

## What it asks
It asks a few questions. Each one explains itself and comes with a recommendation; Enter takes the suggested answer. You see all
your choices once more before anything is installed.

| Question | What to answer |
|---|---|
| Time zone | Detected for you. Or type a big city, e.g. `new york` |
| Folder for movies and shows | Enter for the server's own disk, or a big disk / NAS folder like `/mnt/media` |
| Tailscale (watch from anywhere, privately) | `y`, then press Enter and sign in through the link it shows. Free account. Can be added later |
| VPN for downloads | Mullvad, Proton VPN, NordVPN, Surfshark, AirVPN, IVPN, FastestVPN, Windscribe, or any VPN that gives you a WireGuard file |
| Claude helper | Optional AI help, needs a paid Claude plan or API key. See [Connect Claude](docs/connect-claude.md) |
| Automatic security updates | `y`. The system then installs its own security fixes every day |
| Tell you about new versions | `y`. A line on the start page; nothing installs by itself |

**With a VPN:** make a WireGuard configuration on your VPN's website, copy the whole file and paste it when asked. The
installer checks it and tries the connection first, so a wrong key shows up right away.
**Without a VPN:** you get Jellyfin only (watching your own files).

Changed your mind, typed something wrong, or closed the window? **Run the same command again.** It keeps your
passwords and settings, and asks whether to change the VPN.

Then it installs everything:
- **Passwords and keys:** every one is generated automatically and stays on the server.
- **App wiring:** the apps are connected to each other.
- **HTTPS:** each app gets an `https://<server>.<tailnet>.ts.net` address. Turn on **MagicDNS** and **HTTPS Certificates**
  in the Tailscale admin console (DNS page) first.
- **Self-test:** a full self-test runs at the end.

## After installing
- **With the Claude helper:** open the Claude page (the installer prints its address) and sign in. It walks you through the last steps in plain language.
- **Without it:** follow [Finish the setup yourself](docs/finish-setup.md), about 10 minutes.

The guides are also on the server, in `/srv/media/docs/`.

**Later:** `sudo media-update` installs a new version (the control page tells you when there is one), and `sudo media-uninstall` removes everything except your movies and shows.
What changed: [What's new](CHANGELOG.md).

## Requirements
- Its own machine or VM (on Proxmox: the command above makes one) with Debian 12/13 or Ubuntu 22.04/24.04/26.04 (64-bit), 2 GB RAM minimum (4 GB+ recommended).
- Best on a machine that does nothing else. On a personal Linux computer the installer asks whether other devices may open it, or only that computer.
- At home, behind your router. Not a rented server: its pages would be open to the internet.
- 20 GB free minimum, 100 GB+ recommended.
- Optional: a free Tailscale account for remote access, and a VPN account with WireGuard for downloads.
- A graphics card is passed to Jellyfin automatically if there is one.

## When something breaks
The server checks its apps, internet connection and VPN every few minutes and sends an alert to your phone through the free **ntfy**
app when one stops working, and again when it recovers. Every night it also runs a full self-test, which includes disk space, and alerts you
only if something is wrong. [Turning on phone alerts](docs/finish-setup.md) takes a minute.

It can't warn you when the whole server is off or your internet is down, because the alerts come from the server itself.

![The start page, with links to watch, ask for something and see the status](images/start.png)

![Status page with healthy apps](images/status.png)

## Privacy and access
- **Reachability:** the server is only reachable on your home network and your own tailnet.
- **No statistics, no account.** What the server does contact is listed in the [questions and answers](docs/faq.md).

## Why it's reasonable to let Claude in
The Claude helper is optional and off unless you say yes. If you do, it gets full admin rights, but **on the media server only**:
- **It has no login for anything else.** Not your computers, router, NAS or Proxmox.
- **A fence blocks it** from other devices on your home and Tailscale networks.
- **The real walls are yours:** give the server its own VM, and better still its own network (VLAN). Then your router keeps it away from everything else, whatever happens on the server.
- **So the most it can break is the media server** (and the NAS folder, if you connect one). The server you can set up again.
- **`sudo media-bot off`** cuts its access at once.

It can still make mistakes on the server itself, and what it reads there to help you goes to Anthropic. The whole story: [Is Claude safe to use here?](docs/claude-safety.md)

## Unattended install
```
curl -fsSL https://github.com/Crispylicous/Medialicious/releases/latest/download/install.sh | sudo MS_TZ=Europe/London MS_TS_AUTHKEY=tskey-auth-... \
  MS_VPN_PROVIDER=mullvad MS_WG_CONF=/root/wireguard.conf MS_VPN_COUNTRY=Switzerland bash -s -- --yes
```
Other settings: `MS_MEDIA_DIR`, `MS_USE_TS=n`, `MS_USE_CLAUDE=y`, `MS_AUTO_SECURITY=n`, `MS_UPDATE_CHECK=n`, and `MS_WG_KEY` + `MS_WG_ADDR` (+ `MS_WG_PSK`) instead of `MS_WG_CONF`.
If the VPN doesn't connect it stops with an error instead of installing half a server.

## Good to know
- Use it only for things you're allowed to download and watch where you live.
- **It's new.** It is tested on fresh Debian, Ubuntu and Proxmox machines, but not yet with every VPN provider, on a Raspberry Pi or with every graphics card.
  [Tell us how it went](https://github.com/Crispylicous/Medialicious/issues/new/choose).
- **How it's made:** by one person as a hobby, with a lot of help from Claude for writing and testing the code.
- It comes as is, without a guarantee. Keep a copy of anything you can't lose.
- This installer is free to use, change and share under the [MIT license](LICENSE).
- The pictures show a test server with free films by the [Blender Foundation and Blender Studio](https://studio.blender.org/films/) (CC BY).
- The apps it installs (Jellyfin, Sonarr, Radarr and the others) are separate projects with their own licenses.

