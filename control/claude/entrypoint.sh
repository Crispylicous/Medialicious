#!/bin/bash
# Claude panel entrypoint: SSH setup for 'ssh media', then ttyd (password-protected) serving one shared tmux session.
set -eu
mkdir -p ~/.ssh && chmod 700 ~/.ssh
cat >~/.ssh/config <<'EOF'
# The media server itself. Claude runs commands there; sudo is logged on the server.
Host media
  HostName host.docker.internal
  User mediabot
  IdentityFile /work/ssh/id_ed25519
  IdentitiesOnly yes
  StrictHostKeyChecking accept-new
  ServerAliveInterval 30
EOF
chmod 600 ~/.ssh/config
[ -n "${CONTROL_PASSWORD:-}" ] || { echo "CONTROL_PASSWORD missing: refusing to start without a password"; exit 1; }
# one shared session: reloading the page or opening it on another device continues the same conversation
exec ttyd --writable --port 7681 --credential "${CONTROL_USER:-admin}:${CONTROL_PASSWORD}" --index /opt/panel/index.html \
  -t titleFixed="Claude - media server" -t fontSize=15 -t disableLeaveAlert=true \
  tmux new-session -A -s claude /usr/local/bin/session.sh
