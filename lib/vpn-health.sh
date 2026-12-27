#!/bin/sh
# Health check for qBittorrent. Healthy = web page answers AND it listens on the VPN address.
# After gluetun reconnects, qBittorrent can lose its VPN socket and stall every torrent while the web page still works.
# deunhealth restarts the container when this fails 3 times. No VPN address = not our problem (gluetun handles it).
UDP="${UDP_TABLE:-/proc/net/udp}"
[ -n "$SKIP_WEB" ] || wget -qO- http://127.0.0.1:8080/ 2>/dev/null | grep -qi qbittorrent || { echo "web page down"; exit 1; }
A="${TUN_ADDR:-$(ip -4 -o addr show dev tun0 2>/dev/null | awk '{print $4; exit}' | cut -d/ -f1)}"
[ -n "$A" ] || { echo "no vpn address, skipped"; exit 0; }
H=$(echo "$A" | awk -F. '{printf "%02X%02X%02X%02X", $4, $3, $2, $1}')
awk '{print $2}' "$UDP" | grep -q "^$H:" && { echo "ok"; exit 0; }
echo "not listening on the vpn address"; exit 1
