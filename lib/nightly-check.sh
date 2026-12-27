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
  printf '%s\n\nOpen the Claude panel and paste this message, or see /var/log/media-selftest.log' \
    "$(echo "$OUT" | grep -E '^(FAIL|SUMMARY)')" |
    curl -s -m 20 -H "Title: Media server check found a problem" -H "Priority: high" -H "Tags: warning" \
      --data-binary @- "https://ntfy.sh/$TOPIC" >/dev/null
fi
exit $RC
