#!/bin/bash
# What runs inside the shared tmux session of the Claude panel.
cd /work
KEYF=/work/secrets/anthropic-api-key
[ -s "$KEYF" ] && export ANTHROPIC_API_KEY="$(cat "$KEYF")"
clear
cat <<'EOF'

  Welcome! This is Claude, your helper for your media server.

  Just type what you want in plain words and press Enter.
  Claude does the technical work for you and asks before changing anything.

  If Claude asks you to sign in: type /login and press Enter, then follow the link.

  Tips:  copy text by selecting it with the mouse  ·  paste with Ctrl+V (Cmd+V on a Mac)

EOF
FIRST_RUN_PROMPT="Hi! I just installed my media server and I'm new to all of this. Please help me finish setting it up, one small step at a time."
if ! grep -q '^Setup check: done' /work/NOTES.md 2>/dev/null; then
  # until setup is finished (Claude writes "Setup check: done" in NOTES.md), every visit starts with the setup
  if ls /home/claude/.claude/projects/*/*.jsonl >/dev/null 2>&1; then
    claude --continue || claude "$FIRST_RUN_PROMPT"      # pick up where the setup left off
  else
    claude "$FIRST_RUN_PROMPT"
  fi
elif ls /home/claude/.claude/projects/*/*.jsonl >/dev/null 2>&1; then
  claude --continue || claude     # after a restart: pick up the last conversation
else
  claude
fi
# if Claude is closed (/exit), offer a simple way back instead of a bare shell prompt
while true; do
  echo; read -r -p "  Claude is closed. Press Enter to start it again: " _ || exit 0
  claude --continue || claude
done
