#!/bin/bash
# Nightly self-test (systemd: media-selftest.timer). Without the VPN kill-switch drill.
# Phone alert (ntfy topic NTFY_TOPIC) only when something fails. Log: /var/log/media-selftest.log
set -u
ROOT=${MEDIA_ROOT:-/srv/media}
HERE=$(cd "$(dirname "$0")" && pwd)
TOPIC=$(sed -n 's/^NTFY_TOPIC=//p' "$ROOT/.env")
OUT=$(/usr/bin/python3 "$HERE/selftest.py" 2>&1); RC=$?
{ echo "=== $(date -Is) rc=$RC"; echo "$OUT"; } >>/var/log/media-selftest.log
if [ $RC -ne 0 ] && [ -n "$TOPIC" ]; then
  if grep -q '^CLAUDE=yes' "$ROOT/.env"; then HELP='Open the Claude page and paste this message.'
  else HELP='Open the control page and look for what is red. More help: https://github.com/Crispylicous/Medialicious/blob/main/docs/faq.md'; fi
  printf '%s\n\n%s' "$(echo "$OUT" | grep -E '^(FAIL|SUMMARY)')" "$HELP" |
    curl -s -m 20 -H "Title: Media server check found a problem" -H "Priority: high" -H "Tags: warning" \
      --data-binary @- "https://ntfy.sh/$TOPIC" >/dev/null
fi
exit $RC
