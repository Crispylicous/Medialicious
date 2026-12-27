# First-time setup, step by step

From nothing to watching on your TV. Plan about an hour, most of it waiting. You don't need to know Linux: you copy one
command, answer a few questions, and click through some web pages.

**Contents:** [1. Pick a machine](#1-pick-a-machine) · [2. Get your accounts ready](#2-get-your-accounts-ready) ·
[3. Run the command](#3-run-the-command) · [4. Answer the questions](#4-answer-the-questions) ·
[5. When it says "All done!"](#5-when-it-says-all-done) · [6. Last steps](#6-last-steps) · [If something goes wrong](#if-something-goes-wrong)

## 1. Pick a machine
| You have | Do this |
|---|---|
| **Proxmox** | Nothing to prepare. One command makes the VM and installs everything. See [Install on Proxmox](proxmox.md), then come back to step 2 |
| **A spare PC or mini PC** | Install [Debian 13](https://www.debian.org/download) on it. This **erases that PC**. During the Debian install, leave the *root password* empty (your own user can then use `sudo`), and tick *SSH server* and *standard system utilities*; you don't need a desktop |
| **Another VM program** | Make a VM with Debian 12/13 or Ubuntu 22.04/24.04/26.04, connected to your home network (often called *bridged*) |

It needs 4 GB of memory or more (2 GB is the minimum) and 100 GB of disk or more. Movies need the most room: count on 5 to 15 GB each.
Use a machine that does nothing else, and connect it with a network cable if you can.
**Not on a rented server:** its pages would be open to the whole internet. The installer refuses there.

## 2. Get your accounts ready
All of these are optional, and you can add them later by running the command again.

**A VPN, for downloads.** Without one you get Jellyfin only, for watching files you already have. You need a VPN that offers **WireGuard**:
1. Sign in on your VPN's website and look for **WireGuard**, often under *Downloads*, *Devices* or *Manual setup*.
2. Create a configuration. If it asks for a system, choose Linux or Router. Pick a country near you.
3. Download the file. It is a small text file that starts with `[Interface]`. Keep it private: it is the key to your VPN.

**Tailscale, for watching away from home.** Free for personal use. It is a private network between your own devices.
1. Make an account at https://tailscale.com
2. On https://login.tailscale.com/admin/dns turn on **MagicDNS** and **HTTPS Certificates**.
3. Install the Tailscale app on your phone and sign in with the same account.

**Claude, an AI helper.** The helper on the server needs a paid plan. The free plan can help you too, in another way.
See [Connect Claude](connect-claude.md) and [Use the free Claude plan](claude-free.md).

## 3. Run the command
**On Proxmox:** follow [Install on Proxmox](proxmox.md) instead of this step.

1. Open a terminal on the new machine: use its own screen and keyboard, or from another computer (Windows: *Terminal*, Mac: *Terminal*) type
   `ssh yourname@address` with the user name you chose and the machine's address.
2. Paste this and press Enter. It may ask for your password; nothing appears while you type it.
```
sudo bash -c "$(curl -fsSL https://github.com/Crispylicous/Medialicious/releases/latest/download/install.sh)"
```
If it says `curl: command not found`, run `sudo apt update && sudo apt install -y curl` first.
If it says `sudo: command not found` or that you are *not in the sudoers file*, type `su -`, enter the root password you chose while installing Debian, and then paste
the command without the word `sudo`.

## 4. Answer the questions
Every question comes with a short explanation and a recommendation. Pressing Enter takes the answer in brackets.

| It asks | Answer |
|---|---|
| Time zone | Usually right already. Or type a big city, like `chicago` |
| Folder for movies and shows | Enter, unless you have a big disk or NAS folder for them |
| Use Tailscale? | `y` if you want to watch away from home. It then shows a link: open it on any device and sign in |
| Do you have a VPN account? | `y` if you made the file in step 2 |
| Which VPN? | Its name, or `other` |
| Tailscale auth key | Just press Enter and use the link |
| Paste the WireGuard file | Open the file in a text editor, copy **everything**, paste, press Enter. It stays hidden while you paste. The connection is tried right away |
| Which country? | A country where your VPN has servers. Nearby is fastest |
| Add the Claude helper? | `y` only with a paid Claude plan or an API key. [Is that safe?](claude-safety.md) |
| Install security updates automatically? | `y` |
| Tell you about new versions? | `y` |
| Start the installation with these choices? | Check the list above it. `n` stops; then run the command again |

Then it works by itself, usually 5 to 15 minutes. Leave the window open. If it closes anyway, run the same command again.

## 5. When it says "All done!"
You see the address for watching, the address of your control page, and your **user name and password**.
1. **Save that password now** in a password manager. It works in every app.
2. Open the address behind **Watch:** and sign in to Jellyfin. It looks like `http://192.168.1.50:8096`, or `https://<your server>.ts.net` with
   Tailscale. If you see Jellyfin's home page, your server works.
3. Open the address behind **Your server:** and **bookmark it**. It links to every app and shows whether all is well.

If the self-test shows a red `FAIL`, see [below](#if-something-goes-wrong).

## 6. Last steps
- **With the Claude helper:** open its page, sign in, and it goes through the rest with you: [Connect Claude](connect-claude.md).
- **Without it:** [Finish the setup yourself](finish-setup.md), about 10 minutes: phone alerts, where to search, family logins.

Then:
- **On your TV and phone:** install the Jellyfin app, enter the same address and sign in. A TV without Tailscale can use the
  `http://...:8096` address at home.
- **For your family:** give them a Jellyfin login and two addresses, Jellyfin to watch and Seerr to ask for something new.
- **So the address never changes:** in your router, reserve a fixed address for the server (often called *DHCP reservation*).

Safer still, and watching from elsewhere: [Recommendations](recommendations.md). More answers: [Questions and answers](faq.md).

## If something goes wrong
| What you see | What to do |
|---|---|
| The window closed or you typed something wrong | Run the same command again. It keeps what was already done |
| The VPN doesn't connect | Make a new WireGuard file on the VPN's website and run the command again. Each file can usually be used on one machine only |
| A page doesn't open | Wait a few minutes after the install, and check that you typed `http://` and the number at the end |
| It works at home but not elsewhere | Tailscale has to be on, on the phone or computer you are using |
| A red `FAIL` in the self-test | Run it once more: `sudo python3 /srv/media/installer/lib/selftest.py`. Still there? Ask Claude, also possible with the [free plan](claude-free.md), or [ask on the project page](https://github.com/Crispylicous/Medialicious/issues/new/choose) |
| "other software on this machine already uses these ports" | Something else runs there already. Use a fresh machine or VM; nothing was changed |
