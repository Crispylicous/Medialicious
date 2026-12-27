# What's new

## 0.7.0
- **The control page is now your start page:** it links to every app, uses plain words, and tells you when a new version is out.
- **`sudo media-update`** installs a new version. It saves your settings first and goes on if your window closes.
- **`sudo media-uninstall`** removes everything except your movies and shows.
- Every question now explains itself and has a recommendation, and you see all your choices before anything is installed.
- The system can install its own security fixes every day (it asks).
- The installer checks first whether other software uses the same ports, and refuses on a machine that is open to the internet.
- On a personal computer it asks who may open the media server: every device at home, or only that computer. The Claude helper isn't offered there.
- **Windows 11 (beta):** one command sets it up on the PC you already have. See [Install on a Windows 11 PC](docs/windows.md).
- Ubuntu 26.04 is supported. The install command looks a little different now, because the old form freezes there.
- New guide: [Is it safe to let Claude run on this server?](docs/claude-safety.md)

Coming from 0.6.1 or older: run the install command once more. After that, `sudo media-update` works.

## 0.6.1
- Jellyfin shows a normal server name, and the Claude link on the control page is readable.

## 0.6.0
- One command for Proxmox that makes the VM too. First-time setup guide, free Claude plan guide, recommendations.

## 0.5.0
- First public version.
