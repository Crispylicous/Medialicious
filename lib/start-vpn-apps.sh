#!/bin/bash
# Boot helper: start the containers that share gluetun's network once the VPN is healthy.
# At boot Docker may try them before gluetun runs ("cannot join network of a non running container")
# and never retries, even with restart: always. Run by start-vpn-apps.service.
set -u
G=${VPN_CONTAINER:-gluetun}
for _ in $(seq 1 120); do                      # up to 10 minutes
  [ "$(docker inspect -f '{{.State.Health.Status}}' $G 2>/dev/null)" = healthy ] && break
  sleep 5
done
if [ "$(docker inspect -f '{{.State.Health.Status}}' $G 2>/dev/null)" != healthy ]; then
  echo "gluetun is not healthy after 10 minutes; nothing started"; exit 1
fi
GID=$(docker inspect -f '{{.Id}}' $G)
rc=0
for c in $(docker ps -a --format '{{.Names}}'); do
  read -r mode running < <(docker inspect -f '{{.HostConfig.NetworkMode}} {{.State.Running}}' "$c")
  [ "$mode" = "container:$GID" ] || continue
  if [ "$running" = true ]; then
    # Docker may have started qBittorrent a moment before the tunnel was up: then it listens on the wrong address
    # and torrents stall while its page looks fine. Its own health script knows; a restart fixes it.
    good=1
    if docker exec "$c" test -f /config/vpn-health.sh 2>/dev/null; then
      good=0
      for _ in 1 2 3 4 5 6; do docker exec "$c" sh /config/vpn-health.sh >/dev/null 2>&1 && { good=1; break; }; sleep 5; done
    fi
    if [ $good = 1 ]; then echo "$c already running"
    elif docker restart "$c" >/dev/null; then echo "$c restarted (it had started before the VPN)"
    else echo "$c FAILED to restart"; rc=1; fi
  elif docker start "$c" >/dev/null; then echo "$c started"
  else echo "$c FAILED to start"; rc=1; fi
done
exit $rc
