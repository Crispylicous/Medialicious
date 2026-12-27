# Install on a Windows 11 PC (beta)

You can run Medialicious on the Windows PC you already have, for example a gaming PC. TVs, phones and laptops in your home
can then watch from it.

**This is a beta.** It is newer and less tested than the normal install. A small separate computer or an old PC with Debian is
still the better choice if you have one: it can stay on day and night, and it is not the PC you do your banking on.

## What you need

- Windows 11, version 22H2 or newer (Windows 10 is not supported), with an Intel or AMD processor
- 8 GB of memory; 16 GB is better if you also play games on it
- 40 GB free space, plus room for your movies and shows
- To download things: a VPN account, the same as for the normal install

## Install

1. Right-click the Start button and choose **Terminal** (or **PowerShell**).
2. Paste this line and press Enter:

   ```powershell
   irm https://github.com/Crispylicous/Medialicious/releases/latest/download/windows.ps1 | iex
   ```

3. Click **Yes** when Windows asks for permission.
4. It first turns on WSL, the part of Windows that can run Linux. If Windows has to restart for that, sign in again afterwards and the
   setup goes on by itself.
5. Answer the questions. Every one comes with a recommendation, and you see all your choices before the media server is set up.
6. At the end it shows your password. Save it. A **Medialicious** shortcut is now on your desktop.

Then follow [the last steps](finish-setup.md).

## The questions

| Question | Recommended |
|---|---|
| Only this PC, or every device in your home? | Every device, on a PC that stays at home. Only this PC, on a laptop you also use on other people's Wi-Fi |
| Is this your own home network? (only asked if Windows calls it "public") | Yes at home. Other devices can't reach the PC otherwise |
| Keep the PC awake while plugged in? | Yes, if you watch on a TV or phone. It uses more electricity |
| Start by itself when you sign in? | Yes |
| How much memory may it use? | The number it suggests, 4 to 8 GB |
| Which drive? | The one with the most room, but not a USB drive you unplug |
| VPN, security updates, new versions | See [what it asks](https://github.com/Crispylicous/Medialicious#what-it-asks) |

"Every device in your home" opens three pages: Jellyfin, the requests page and the start page, and only on networks that Windows
knows as private. Everyone on your home network can then see their sign-in pages.
The other apps (Sonarr, Radarr and so on) open only on the PC itself.

To change an answer, run the same command again.

## Is it safe on my everyday PC?

- It runs in its own Linux inside Windows (WSL, made by Microsoft). Your Windows files are **not connected** to that Linux, and
  it can't start Windows programs. The setup checks the first part and stops if it isn't so.
- **This is a fence, not a wall.** The apps run in containers, which is one more layer. But someone who hacks an app,
  breaks out of its container and becomes admin of that Linux could connect your Windows drive again. A separate computer doesn't have
  that problem. If you keep things on this PC you can't afford to lose or leak, use a separate one.
- The Claude helper is not offered here, for the same reason.
- Don't open ports on your router for it.

## Good to know

- **It runs while the PC is on and you are signed in to Windows.** After a restart, sign in and give it about two minutes. When the PC sleeps, nobody
  can watch.
- **Your movies** are in this folder. Paste it into the address bar of Explorer:
  `\\wsl.localhost\Medialicious\srv\media\data`
- **Update:** open Terminal and run `wsl -d Medialicious -u root media-update`
- **Need all memory for a game?** Start menu, **Stop Medialicious**. **Start Medialicious** turns it on again.
- **Disk space:** the setup sets a maximum: what your drive had free at that moment, minus 20 GB for Windows. When you delete movies
  the free space comes back inside the media server, but Windows doesn't always get it back.
- **Graphics card:** not used yet. Most phones, TVs and browsers play movies without it.
- **Other Linux systems in WSL:** if you open the server to your home, the setup changes WSL's network mode to "mirrored" for
  all of them, and the memory limit counts for all of them together. Your old settings file is kept next to the new one (`.wslconfig.bak-...` in your user folder).

## Other devices can't open it

1. Is the PC on, awake and signed in?
2. Settings, Network & internet, your network: it must say **Private network**.
3. Did you answer "every device in your home"? If not, run the command again.
4. Use the PC's address, not `localhost`. The setup showed it at the end; it looks like `http://192.168.1.20:8096`.
5. A different antivirus or firewall program can also block it.

## Remove it

**This also deletes the movies and shows stored in it.** Copy the ones you want to keep out of the folder above first. Then:

```powershell
$env:MEDIA_ACTION='remove'; irm https://github.com/Crispylicous/Medialicious/releases/latest/download/windows.ps1 | iex
```
