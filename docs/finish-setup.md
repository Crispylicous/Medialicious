# Finish the setup yourself

About 10 minutes. Skip what you don't need. (Rather have help? [Connect Claude](connect-claude.md), or use the
[free Claude plan](claude-free.md).)

**Addresses.** With Tailscale: `https://<your server>.ts.net` plus the number after "https" below. On your home network:
`http://<server address>` plus the number after "home". The control page lists every app and whether it is running.

| App | What for | home | https |
|---|---|---|---|
| Jellyfin | watching | :8096 | (none) |
| Seerr | asking for movies and shows | :5055 | :8443 |
| Prowlarr | where to search | :9696 | :19696 |
| SABnzbd | Usenet downloads | :8081 | :18081 |
| Control page | links to every app, and is everything OK? | :3003 | :13003 |

**The control page is the one to bookmark:** it links to all the others.

Sign in everywhere as `admin` with the password the installer showed. Without a VPN you only have Jellyfin and the control
page, so skip steps 4, 5 and 6.

1. **Watch.** Open Jellyfin and sign in. Install the Jellyfin app on your TV or phone and use the same address there.
   Your own files go in the `movies` and `tv` folders inside your media folder.
2. **Save the password** in a password manager, then delete the copy on the server: `sudo rm /srv/media/credentials.txt`.
   Do step 3 first: that file also has the alert topic.
3. **Phone alerts.** Install the free **ntfy** app, tap **+**, and enter the topic from `sudo cat /srv/media/credentials.txt`.
   You only get a message when something breaks or recovers.
4. **Add places to search (indexers).** An indexer is a website that lists what's available to download. In Prowlarr:
   **Indexers** -> **Add Indexer**, pick one, **Test**, **Save**. If the test mentions Cloudflare, add the tag `flaresolverr`.
   Sonarr and Radarr get it automatically.
5. **Usenet (only if you pay for it).** In SABnzbd: gear icon -> **Servers** -> **Add Server**, with the details from your provider.
6. **Try it.** Open Seerr, sign in with your Jellyfin login, search for a movie and click **Request**. A while later it's in Jellyfin.
7. **Family and friends.** Jellyfin -> **Dashboard** -> **Users** -> **+**. They use the same login in Seerr.
8. **Keep Tailscale connected.** At https://login.tailscale.com/admin/machines find this server, click **...** and choose
   **Disable key expiry**. Otherwise it drops off after about 6 months.

## Keep it healthy
- **New versions.** The control page tells you when there is one. Install it with `sudo media-update`. It first saves your settings
  in `/srv/media/backups`, and it keeps your passwords and media. Watching stops for a few minutes.
- **Security fixes for the system** (Debian or Ubuntu) install by themselves every day. Some only take effect after a restart, so restart the server
  about once a month: `sudo reboot`.
- **A copy somewhere else.** The backups above are on the same disk, so they don't help if the disk breaks. Now and then, copy the newest file from `/srv/media/backups`
  to another computer. It contains your passwords and keys: keep it private. In a VM, a backup of the whole VM is even easier.

## Something is wrong?
- **Check everything:** `sudo python3 /srv/media/installer/lib/selftest.py`, or the button on the control page.
- **Restart one app:** the button on the control page, or `cd /srv/media && sudo docker compose restart <app>`.
- **See what an app says:** `cd /srv/media && sudo docker compose logs --tail 50 <app>`.
- **Repair:** `sudo media-update --repair` runs the newest version again. It keeps your settings and passwords.
- **Remove it:** `sudo media-uninstall` takes away the apps and their settings. Your movies and shows stay.
- **Still stuck?** [Ask for help](https://github.com/Crispylicous/Medialicious/issues/new/choose), and paste the self-test in your question.
