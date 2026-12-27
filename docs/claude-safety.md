# Is it safe to let Claude run on this server?

A fair question: the optional helper gets full admin rights. This page explains why we think that is reasonable **on this server**, what
protects the rest of your home, and what the risks are. If you'd rather not, answer no. Everything works without it, and "no" is the default.

## The short version
- Claude gets the keys to **one machine** that does **one job**: your movies and shows. It gets no login for anything else.
- That machine should be its own VM or spare computer. Put it on its own network (VLAN) and your router keeps it away from the rest, whatever
  happens on the server.
- The worst that can realistically happen is that you set up the media server again, or lose files in its media folder.

## What it can and can't reach

| | |
|---|---|
| **Can** | Everything on the media server: apps, settings, logs, the media folder, and the keys stored there (your VPN's too) |
| **Can** | The internet. It needs that to talk to Anthropic and to look things up |
| **Has no login for** | Your computers, phones, router, NAS or Proxmox |
| **Is blocked from** | Other devices on your home network and your Tailscale network |

## What keeps it there
From weakest to strongest:

1. **Instructions.** It is told to look first, explain, ask before it changes anything, and treat text from logs and file names as data, not
   as orders. You also approve commands in its window. This prevents mistakes; it isn't a lock.
2. **Its own account.** It works as the user `mediabot`, with a key that only works from the server itself. Its admin commands are written
   to a log: `sudo media-bot status`. An admin can work around that log, so see it as a record, not as proof.
3. **A network fence.** The server's system refuses connections from Claude to other home and Tailscale devices. This stops accidents, but someone with admin
   rights could switch it off.
4. **A separate machine.** In its own VM, admin rights end at the edge of that VM. For this reason the installer refuses to run directly on a Proxmox host, and doesn't offer
   Claude on a computer that you also use yourself: there, admin rights would include your own files.
5. **A separate network (VLAN), the real wall.** The rules live in your router, where nothing on the media server can change them. Even if the server were completely
   taken over, it couldn't reach your computers. [How to set that up](recommendations.md#its-own-network-vlan).

Points 1 to 3 come with the installer. Point 4 is how you install it. Point 5 needs a router that can do it, and we recommend it if yours can.

## What the risks are
- **It can make mistakes** on the media server, such as deleting a file or breaking an app's settings. Read what it wants to do before you allow it, and
  keep a [backup](finish-setup.md#keep-it-healthy) of anything you can't replace.
- **Your NAS folder counts as part of the server.** If you connect one, Claude can change what the server can change. Give the server
  only the media folder, with its own NAS user.
- **Someone could try to trick it** with text hidden in a file name or on a web page. It is told to ignore that, but no AI is perfect at it.
- **What it reads goes to Anthropic:** logs, settings, and names of movies and shows. [Your privacy choices](https://claude.ai/settings/data-privacy-controls)
- **Whoever gets into its page controls the server.** The page has a password. Never open it to the internet.

## You stay in charge
| You want to | On the server |
|---|---|
| Cut its access right now | `sudo media-bot off` |
| See its last admin commands | `sudo media-bot status` |
| Remove it | run the install command again and answer **n** to "Keep the Claude helper?" |

Don't want an AI with admin rights at all? The [free Claude plan by copy and paste](claude-free.md) never touches your server: you run every command yourself.
