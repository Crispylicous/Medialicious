# Get help with the free Claude plan

The helper that lives on the server needs a paid Claude plan. With a **free** account you can still get good help: you talk to Claude at
https://claude.ai, and you carry the text back and forth.

| | Free plan (this page) | [Helper on the server](connect-claude.md) |
|---|---|---|
| Cost | nothing | paid Claude plan or API key |
| Who does the work | you copy, paste and run the commands | Claude, after you say yes |
| Claude can see | only what you paste | the server's logs and settings |
| Limits | fewer messages; when they run out, wait a few hours | more, depending on the plan |

## Set it up once (5 minutes)
1. Make a free account at https://claude.ai and sign in.
2. In the menu choose **Projects** and create one, for example "My media server". (Free accounts can have a few projects.)
3. Add these pages to the project's files, so Claude knows your server: [first-time-setup.md](first-time-setup.md),
   [finish-setup.md](finish-setup.md) and [faq.md](faq.md). On GitHub, open a page and use the download button.
4. Paste this into the project's instructions:

```
I run a home media server that was set up by the installer described in the project files (Jellyfin, Seerr, Sonarr, Radarr,
Prowlarr, qBittorrent, SABnzbd, Bazarr in Docker, in /srv/media). I am not a Linux expert.
- Help me one small step at a time and wait for my answer before the next one.
- Give me one command at a time to copy, and say in plain words what it does and whether it changes anything.
- First look, then change: start with commands that only read.
- Never ask me for passwords, keys, or the files .env, credentials.txt or compose.yaml.
- Before anything that deletes or overwrites, warn me and tell me how to undo it.
```

No project? Paste the same text as your first message in a normal chat.

## Finish the setup with it
Start a chat in the project and write:

> The install just finished. Go through finish-setup.md with me, one step at a time. I use Tailscale: yes/no. I have a VPN set up: yes/no.

## When something is wrong
1. On the server, run the self-test. It only looks, it changes nothing:
```
sudo python3 /srv/media/installer/lib/selftest.py
```
2. Select the text, copy it, and paste it in the chat with one line about what you notice, for example "My movie doesn't download".
3. Claude may ask to see what one app says. This shows the last lines of its log (here for Radarr):
```
cd /srv/media && sudo docker compose logs --tail 40 radarr
```
4. Run what it suggests, paste the answer back, and go on until it works. Pictures of a web page work too.

**Tip:** ask one thing per chat. Long chats use up the free messages faster.

## Stay safe
- **Look before you paste.** The self-test has no passwords in it, but it can show your server's name and VPN address. Logs can contain more:
  remove anything that looks like a password or a long random key.
- **Never paste** `.env`, `credentials.txt`, `compose.yaml` or your WireGuard file, also not when asked.
- **Don't run what you don't understand.** Ask "what does this do, and can I undo it?" first. Be extra careful with commands that contain `rm`.
- **Privacy:** you choose whether your chats may be used for training: https://claude.ai/settings/data-privacy-controls

## Later: the helper on the server
With a paid plan you can add it at any time. Run the install command again and say yes to the Claude question. See [Connect Claude](connect-claude.md).
