# Security

**Found a security problem?** Please don't post it as a public issue. Use **Security > Report a vulnerability** on the project page if that button is there.
If it isn't, open an issue that only says you found a security problem, without details, and we'll arrange a private way to talk.

This is a hobby project by one person, so there is no guaranteed response time. Only the newest version gets fixes: `sudo media-update`.

## How it is meant to be used
- On its own machine or VM in a home network. **Not** on a rented server or anywhere its ports can be reached from the internet.
- Watch from elsewhere through Tailscale, not by opening ports. See [Recommendations](docs/recommendations.md).

## Good to know when reviewing
- The install command downloads a fixed version and checks it against a SHA-256 built into the command's script. App images are pinned by digest.
  That protects against a damaged or swapped download, not against someone taking over the GitHub account itself.
- Passwords and keys are made on the server and stored in `/srv/media/.env`, readable by root only.
- The control page has no Docker or root access. It leaves requests for a small service that only runs a fixed list of actions.
- `deunhealth` has the Docker socket (it restarts apps that hang) and no network.
- The optional Claude helper has full admin rights on the server by design. See [Is it safe?](docs/claude-safety.md)
- On the home network the pages use plain `http`. With Tailscale you get `https` addresses.
