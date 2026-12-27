# Questions and answers

## Watching
**How do I watch on my TV or phone?**
Install the free Jellyfin app, enter your server's address, and sign in. Away from home you also need Tailscale on that
device, or use the address from a browser on one that has it.

**My TV can't run Tailscale. Can it still watch?**
At home, yes: use the home address, `http://<server address>:8096`. Away from home that TV can't connect.

**Why does a video stutter or keep loading?**
Usually the server is converting it while you watch, because the TV can't play that format or the connection is slow. Try
another Jellyfin app or device first, then a lower quality in the player. A server with a graphics card copes much better,
once you turn it on in Jellyfin: **Dashboard** -> **Playback** -> **Transcoding**.

**Are there subtitles?**
With downloads set up, English subtitles are searched for automatically, and may take a while to appear. Other languages
can be added in Bazarr.

**Can everyone have their own account?**
Yes. In Jellyfin: **Dashboard** -> **Users** -> **+**. Everyone gets their own watch history, and you choose which libraries they see.

## Asking for movies and shows
**How do I ask for something?**
Open Seerr, sign in with your Jellyfin login, search and click **Request**. It appears in Jellyfin when it's ready.
This needs a VPN set up and at least one indexer (see [Finish the setup](finish-setup.md)).

**How long does it take?**
From minutes to days. It depends on whether a good version exists yet and how many people share it. New movies often have no
good version until weeks after the cinema.

**My request does nothing. Why?**
Most often one of these: no indexer added yet, nothing good available yet, or the disk is full. The control page shows
whether everything is running and how much space is left. The server keeps looking by itself, so you don't have to ask again.

**What quality do I get?**
1080p by default, a good balance between picture and disk space.

**Can I get 4K?**
Not out of the box: requests look for 1080p. 4K files are several times bigger, and many TVs and connections can't play them
without the server converting them. You can put your own 4K files in the `movies` folder.

**Can I add my own files?**
Yes. Put them in the `movies` or `tv` folder inside your media folder, one folder per movie or show, then choose **Scan All
Libraries** in Jellyfin's dashboard.

## Everyday use
**Which apps do I need to know?**
Jellyfin to watch and Seerr to ask. The rest works in the background. The control page is for checking that all is well.

**Do my family need all of this?**
No. Give them a Jellyfin login and the two addresses, plus Tailscale if they watch from elsewhere.

**Can strangers get in?**
Nothing is opened to the internet. Only devices on your home network or your own Tailscale network can reach the server.
To go further, see [Recommendations](recommendations.md).

**I got an alert on my phone. What now?**
Wait a few minutes: many problems fix themselves, and you get a second message when it's working again. If not, open the control
page, look for what's red and restart that app there.

**What happens if the VPN stops?**
Downloads stop until it's back, and nothing leaks around it. Watching keeps working.

**What after a power cut or restart?**
Everything starts by itself. Give it a few minutes.

**How much disk space do I need?**
Roughly 5 to 15 GB per movie and 1 to 4 GB per episode in 1080p. When the disk is nearly full, delete things you've watched.
Movies and shows you requested are best deleted in Radarr or Sonarr, so they aren't downloaded again.

**Does it update itself?**
No. App versions are fixed so an update can't surprise you. Running the install command of a newer release updates them and keeps
your settings.

## Changing things
**The disk of my Proxmox VM is too small.**
You can make it bigger or give movies their own disk: [Install on Proxmox](proxmox.md#afterwards).

**I forgot the password.**
On the server: `sudo media-passwd` sets a new one for every app at once.

**Can I add the VPN, Tailscale or Claude later?**
Yes. Run the install command again and answer yes to that question. Your settings stay.

**Can I move my media to a bigger disk?**
Yes. Copy the whole media folder there, then run the install command again and enter the new folder.

**How do I stop everything?**
`cd /srv/media && sudo docker compose down`. Your media and settings stay. Start again with `sudo docker compose up -d`.

## Claude, the optional helper
**Do I need it?** No. Everything works without it.
**Does it work with the free Claude plan?** No, it needs a paid plan or an API key. There is a free way by copy and paste:
[Use the free Claude plan](claude-free.md).
**Can it see my other devices?** It has no logins for them, and a network fence keeps it on the media server.
**Can I remove it?** Yes. Run the install command again and answer no to "Keep the Claude helper?".
