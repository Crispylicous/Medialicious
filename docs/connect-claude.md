# Connect Claude to your media server (optional)

Claude is an AI helper that can look after your server. You type what you want in plain words, and it does the technical
work: finish the setup with you, find out why a movie isn't downloading, explain an alert, add a user.
Everything on the server works without it.

## Before you decide
- **Cost:** you need a paid Claude plan (Pro or higher), or an Anthropic API key that is billed by use. The free Claude plan
  doesn't include this. See "No paid plan?" below for a free way to get help.
- **Access:** Claude gets full admin rights on this media server and nothing else. It has no logins for your other devices, and
  a network fence keeps it from reaching your router, NAS, other computers or the machine your server runs on.
  It is told to ask before changing anything, and every admin command is logged.
- **Give the media server its own machine:** a VM or a spare computer. Admin rights include everything on that machine, and an
  admin could in theory switch the fence off. A separate VM is what really keeps the rest of your home apart.
- **Privacy:** what Claude reads here to help you (logs, settings, names of movies and shows) is sent to Anthropic. On a
  personal plan you choose whether your chats may be used for training: https://claude.ai/settings/data-privacy-controls

## 1. Add it
Say **yes** to "Add the Claude helper?" during the install. Already installed without it? Run the same install command
again, press Enter through the other questions and say yes to that one. Nothing else changes.

## 2. Open the Claude page
The installer prints the address at the end:
- with Tailscale: `https://<your server>.ts.net:13004`
- on your home network only: `http://<server address>:3004`

You can also click **Claude** at the top of the control page. Your browser asks for a name and password: use `admin` and the
password the installer showed you.

## 3. Sign in to Claude (once)
**With a Claude plan (easiest):**
1. If it asks how you want to sign in, choose the Claude account with a subscription. (No question? Type `/login` and
   press Enter.)
2. It shows a long link. Open it in your browser. If clicking doesn't work, press `c` to copy it.
3. Sign in and approve. If the website shows you a code, copy it, paste it in the Claude page and press Enter.

**With an API key instead:** make one at https://platform.claude.com, then run `sudo media-claude-key` on the server and
paste it there (it stays hidden). Never paste a key into the chat. If Claude asks whether to use the key it found, say yes.

If it asks whether you trust the folder `/work`, say yes. That is Claude's own folder on your server.

## 4. Let it finish the setup
Claude starts by itself and goes through the last steps with you, one at a time. Later, just open the page and ask, for example:
- "Why isn't my movie downloading?"
- "I got an alert that the VPN is down. What's wrong?"
- "Add a user for my sister."

It asks before it runs commands or changes things. Read what it wants to do, then allow it or not.

## 5. Use it from your phone
- **With Tailscale on your phone:** open the same `https://` address. It's the same conversation as on your computer.
- **With the Claude app (Claude plan only, not an API key):** type `/remote-control` in the Claude page and choose
  **Enable Remote Control**. The conversation then appears in the Claude app under **Code**. Type it again if the server
  has restarted.

## No paid plan? The free way
The helper on the server can't use the free plan, but the normal chat at https://claude.ai can still help you, by copy and paste:
1. On the server run `sudo python3 /srv/media/installer/lib/selftest.py`
2. Copy the result into the chat and write what's wrong.
3. Do the steps it suggests yourself.

The result has no passwords in it, but it can show your server's name and VPN address. Never paste `.env` or
`credentials.txt`.

## Turn it off or remove it
| You want to | Do this on the server |
|---|---|
| Cut its access right now | `sudo media-bot off` (back on: `sudo media-bot on`) |
| See what it did | `sudo media-bot status` |
| Remove it | run the install command again and answer **n** to "Keep the Claude helper?" |
| Also delete its sign-in, chats and notes | after removing it: `sudo rm -r /srv/media/control-center` |

## If something doesn't work
- **The page doesn't open:** `cd /srv/media && sudo docker compose restart claude-center`, then wait a minute.
- **"Can't reach the server" in Claude:** `sudo media-bot status` must say ON.
- **Sign-in link doesn't work:** type `/login` again for a new link; they expire.
