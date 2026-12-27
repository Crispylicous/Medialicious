#!/usr/bin/env bash
# Medialicious media server installer for Proxmox, version @@VERSION@@
#   Paste into the Proxmox shell:  bash -c "$(curl -fsSL @@BASE_URL@@/proxmox.sh)"
# Asks a few questions, creates a Debian 13 VM and runs the normal installer inside it.
# On the Proxmox host itself it only creates that one VM; nothing is installed there and no other VM is touched.
# Everything is in functions, so bash has read the whole script before anything runs.
set -euo pipefail

IMAGE_DIR=https://cloud.debian.org/images/cloud/trixie/latest
IMAGE=debian-13-generic-amd64.qcow2
USER_NAME=admin
WORK="" VMID="" CREATED=0 STARTED=0 KEY_IN_VM=0

say()  { printf '%s\n' "$*"; }
step() { printf '\n\033[1m==> %s\033[0m\n' "$*"; }
ok()   { printf '  \033[32mok\033[0m  %s\n' "$*"; }
warn() { printf '  \033[33m!!\033[0m  %s\n' "$*"; }
die()  { printf '\n\033[31mStopped:\033[0m %s\n' "$*" >&2; exit 1; }

cleanup() {
  local rc=$?
  trap - EXIT; trap '' INT TERM HUP
  stty echo </dev/tty 2>/dev/null || true
  if [ "$KEY_IN_VM" = 1 ]; then remove_key || true; fi
  if [ "$CREATED" = 1 ] && [ "$STARTED" = 0 ]; then
    say "Removing the unfinished VM $VMID ..."
    qm destroy "$VMID" >/dev/null 2>&1 || say "Could not remove VM $VMID. You can delete it in the Proxmox web page."
  fi
  if [ -n "$WORK" ]; then rm -rf "$WORK"; fi
  exit "$rc"
}

# ask VARIABLE "question" "default" check-function : repeats until the answer is good
ask() {
  local var=$1 q=$2 def=$3 check=$4 a
  while :; do
    if [ -n "$def" ]; then read -rp "  $q [$def]: " a </dev/tty; else read -rp "  $q: " a </dev/tty; fi
    a=${a:-$def}
    if "$check" "$a"; then printf -v "$var" '%s' "$a"; return; fi
  done
}
yes_no() {   # yes_no "question" default(y|n)
  local a
  while :; do
    read -rp "  $1 (y/n) [$2]: " a </dev/tty; a=${a:-$2}
    case "${a,,}" in y|yes) return 0;; n|no) return 1;; *) say "  Please type y or n.";; esac
  done
}
number() {   # number VALUE MIN MAX WHAT
  if [[ "$1" =~ ^[0-9]{1,6}$ ]] && [ "$((10#$1))" -ge "$2" ] && [ "$((10#$1))" -le "$3" ]; then return 0; fi
  say "  Please type a $4 from $2 to $3, just the number."; return 1
}
check_name()    { [[ "$1" =~ ^[a-zA-Z0-9]([a-zA-Z0-9-]{0,30}[a-zA-Z0-9])?$ ]] || { say "  Use letters, numbers and dashes only."; return 1; }; }
check_id()      {
  number "$1" 100 999999 "VM number" || return 1
  if [ -n "$(find /etc/pve/nodes -name "$1.conf" 2>/dev/null)" ]; then say "  Number $1 is already used by another VM or container."; return 1; fi
}
check_storage() { grep -qxF -- "$1" <<<"$STORAGES" || { say "  Please type one of the names from the list."; return 1; }; }
check_disk()    { number "$1" 32 100000 "size in GB"; }
check_ram()     { number "$1" 2 1024 "size in GB"; }
check_cores()   { number "$1" 1 "$(nproc)" "number"; }
check_bridge()  { [[ "$1" =~ ^[a-zA-Z0-9_.-]+$ ]] && [ -e "/sys/class/net/$1" ] || { say "  There is no network with that name on this host."; return 1; }; }
check_vlan()    { [ "$1" = none ] || number "$1" 1 4094 "VLAN number (or none)"; }

in_vm() { timeout 90 qm guest exec "$VMID" --timeout 60 -- "$@"; }     # as root in the VM, through the guest agent
remove_key() {
  in_vm sed -i '/ media-stack-setup$/d' /root/.ssh/authorized_keys >/dev/null 2>&1 && KEY_IN_VM=0
}
vm_ip() {
  timeout 10 qm guest cmd "$VMID" network-get-interfaces 2>/dev/null | perl -MJSON -0777 -ne '
    my $d = eval { decode_json($_) } or exit;
    for my $i (@$d) { next if lc($i->{"hardware-address"} // "") ne lc($ENV{MAC});
      for (@{$i->{"ip-addresses"} // []}) { if ($_->{"ip-address-type"} eq "ipv4") { print $_->{"ip-address"}; exit } } }'
}

check_host() {
  [ "$(id -u)" = 0 ] || die "run this as root, in the Shell of your Proxmox host"
  if ! command -v pveversion >/dev/null || ! command -v qm >/dev/null; then
    die "this command is for the Proxmox shell. On a normal Debian or Ubuntu machine use:  sudo bash -c \"\$(curl -fsSL $BASE/install.sh)\""
  fi
  (exec </dev/tty) 2>/dev/null || die "this needs a terminal to ask you a few questions"
  local v; v=$(pveversion | sed -n 's|^pve-manager/\([0-9]*\).*|\1|p')
  [ "${v:-0}" -ge 8 ] || die "Proxmox 8 or newer is needed (this is ${v:-unknown})"
  [ "$(dpkg --print-architecture)" = amd64 ] || die "a 64-bit Intel or AMD machine is needed"
  [ -e /dev/kvm ] || die "virtualization is switched off. Turn on VT-x (Intel) or SVM (AMD) in the BIOS"
  local c; for c in curl genisoimage openssl ssh ssh-keygen perl; do command -v "$c" >/dev/null || die "'$c' is missing on this host"; done
  ok "Proxmox $(pveversion | cut -d/ -f2)"
}

questions() {
  step "A few questions"
  say "  Every question comes with a recommendation. Not sure? Follow it. Pressing Enter takes the answer in [brackets]."
  rec() { printf '  \033[32mRecommended:\033[0m %s\n' "$*"; }
  say
  say "  The VM's name and number, to recognise it in Proxmox."
  rec "Enter for both."
  local def free_mb free_gb p1 p2
  ask NAME "Name for the VM" mediaserver check_name
  def=$(pvesh get /cluster/nextid | tr -dc 0-9)
  ask VMID_WANTED "VM number" "$def" check_id

  local table; table=$(pvesm status --content images | awk 'NR>1 && $3=="active" {printf "%s %d\n", $1, $6/1048576}')
  [ -n "$table" ] || die "no storage on this host can hold VM disks. In Proxmox: Datacenter > Storage, allow 'Disk image'"
  STORAGES=$(cut -d' ' -f1 <<<"$table")
  say; say "  Where the VM's disk goes. Free space per storage:"; awk '{printf "    %-20s %s GB free\n", $1, $2}' <<<"$table"
  def=$(sort -k2,2nr <<<"$table" | sed -n '1s/ .*//p')
  if grep -qx local-lvm <<<"$STORAGES"; then def=local-lvm; fi
  rec "$def, unless you want it on another disk. An SSD is much nicer than a hard disk."
  ask STORAGE "Which storage" "$def" check_storage
  free_gb=$(awk -v s="$STORAGE" '$1==s {print $2}' <<<"$table")
  say; say "  The disk holds the system and, unless you use a NAS or another disk, all movies and shows (count on 5 to 15 GB for a movie)."
  rec "100 GB to try it out or with a NAS, 500 GB or more to keep movies on it. It can grow later, but not shrink."
  while :; do
    ask DISK "Disk size in GB" 100 check_disk
    [ "$DISK" -le "$free_gb" ] && break
    warn "$STORAGE has only $free_gb GB free. If the VM fills up, other VMs on it can stop too."
    if yes_no "Use $DISK GB anyway?" n; then break; fi
  done

  free_mb=$(awk '/^MemAvailable/ {print int($2/1024)}' /proc/meminfo)
  def=4; if [ "$free_mb" -ge 12288 ]; then def=6; fi
  say; say "  Memory and processor. This host has $((free_mb / 1024)) GB of memory free and $(nproc) processor cores."
  rec "Enter for both. 4 GB is enough for one or two people."
  while :; do
    ask RAM "Memory in GB (4 or more is best)" "$def" check_ram
    [ "$((RAM * 1024 + 512))" -le "$free_mb" ] && break
    warn "this host has only $((free_mb / 1024)) GB of memory free right now."
    if yes_no "Use $RAM GB anyway?" n; then break; fi
  done
  def=$(nproc); if [ "$def" -gt 4 ]; then def=4; fi
  ask CORES "Processor cores" "$def" check_cores

  def=vmbr0; if [ ! -e /sys/class/net/vmbr0 ]; then def=$(cd /sys/class/net && ls -d vmbr* 2>/dev/null | head -1) || true; fi
  say; say "  The network the VM is on. A VLAN is a separate network, only if you made one in your router."
  rec "Enter for both. If you do have a VLAN for servers, use it: then the VM can't reach your other devices."
  ask BRIDGE "Network" "$def" check_bridge
  ask VLAN "VLAN (most people: none)" none check_vlan

  say; say "  Password for the VM's own login (user '$USER_NAME'), for its Console page and for sudo."
  rec "a new one from your password manager. You need it rarely, but can't do without it then."
  while :; do
    read -rsp "  Password (hidden, 8 or more characters): " p1 </dev/tty; echo
    if [ "${#p1}" -lt 8 ]; then say "  That is too short."; continue; fi
    read -rsp "  The same password again: " p2 </dev/tty; echo
    [ "$p1" = "$p2" ] && break
    say "  Those were not the same. Try again."
  done
  HASH=$(printf '%s' "$p1" | openssl passwd -6 -stdin)

  say; say "  VM $VMID_WANTED '$NAME': $CORES cores, $RAM GB memory, $DISK GB on $STORAGE, network $BRIDGE$([ "$VLAN" = none ] || echo " VLAN $VLAN")"
  yes_no "Create it?" y || die "nothing was changed"
}

create_vm() {
  step "Downloading Debian 13 (about 400 MB)"
  WORK=$(mktemp -d /var/tmp/media-stack-vm.XXXXXX)
  curl -fL# --retry 3 "$IMAGE_DIR/$IMAGE" -o "$WORK/$IMAGE" || die "the download failed. Check the internet connection and free space in /var/tmp"
  curl -fsSL --retry 3 "$IMAGE_DIR/SHA512SUMS" | awk -v f="$IMAGE" '$2==f' >"$WORK/sum"
  [ -s "$WORK/sum" ] || die "Debian's checksum list has no entry for $IMAGE"
  (cd "$WORK" && sha512sum -c --status sum) || die "the Debian download doesn't match its checksum. Try again"
  ok "checksum matches"

  step "Creating the VM"
  mkdir "$WORK/seed"
  (umask 077
   printf 'instance-id: media-stack-%s\nlocal-hostname: %s\n' "$VMID_WANTED" "$NAME" >"$WORK/seed/meta-data"
   cat >"$WORK/seed/user-data" <<Y
#cloud-config
users:
  - name: $USER_NAME
    groups: [sudo]
    shell: /bin/bash
    lock_passwd: false
    passwd: '$HASH'
ssh_pwauth: false
package_update: true
packages: [qemu-guest-agent, curl, ca-certificates]
runcmd:
  - [systemctl, start, qemu-guest-agent]
Y
   genisoimage -quiet -volid cidata -joliet -rock -o "$WORK/seed.iso" "$WORK/seed/user-data" "$WORK/seed/meta-data")
  local net="virtio,bridge=$BRIDGE"; if [ "$VLAN" != none ]; then net+=",tag=$VLAN"; fi
  VMID=$VMID_WANTED
  qm create "$VMID" --name "$NAME" --ostype l26 --machine q35 --cpu host --cores "$CORES" --memory "$((RAM * 1024))" \
    --scsihw virtio-scsi-single --scsi0 "$STORAGE:0,import-from=$WORK/$IMAGE,discard=on,iothread=1" \
    --scsi1 "$STORAGE:0,import-from=$WORK/seed.iso" --boot order=scsi0 \
    --net0 "$net" --serial0 socket --agent 1 --onboot 1 \
    --description "Media server, made with $BASE" >"$WORK/log" 2>&1 || { tail -5 "$WORK/log"; die "Proxmox could not create the VM (its message is above)"; }
  CREATED=1
  qm resize "$VMID" scsi0 "${DISK}G" >"$WORK/log" 2>&1 || { tail -5 "$WORK/log"; die "could not set the disk size"; }
  qm start "$VMID" >"$WORK/log" 2>&1 || { tail -5 "$WORK/log"; die "the VM did not start (Proxmox's message is above)"; }
  STARTED=1
  ok "VM $VMID is running"
}

by_hand() {
  warn "$1"
  say "  The VM itself is there. Finish by hand: in Proxmox open VM $VMID > Console, log in as '$USER_NAME' and run"
  say "    sudo bash -c \"\$(curl -fsSL $BASE/install.sh)\""
  exit 1
}

install_in_vm() {
  step "First start of the VM (1 to 3 minutes)"
  local ip="" end=$((SECONDS + 420))
  MAC=$(qm config "$VMID" | sed -n 's/^net0:.*virtio=\([0-9A-Fa-f:]*\).*/\1/p'); export MAC
  while [ "$SECONDS" -lt "$end" ]; do ip=$(vm_ip) || true; [ -n "$ip" ] && break; sleep 3; done
  [ -n "$ip" ] || by_hand "The VM didn't report an address. Does its network give out addresses (DHCP) and reach the internet?"
  ok "address: $ip"

  # a one-time key, put in and taken out through Proxmox itself; the VM's own key is read the same way
  ssh-keygen -q -t ed25519 -N '' -C media-stack-setup -f "$WORK/key"
  KEY_IN_VM=1
  in_vm sh -c "umask 077; mkdir -p /root/.ssh && echo '$(cat "$WORK/key.pub")' >>/root/.ssh/authorized_keys" >/dev/null || by_hand "Could not prepare the VM."
  in_vm cat /etc/ssh/ssh_host_ed25519_key.pub | perl -MJSON -0777 -ne 'print decode_json($_)->{"out-data"} // ""' | awk -v ip="$ip" 'NF>1 {print ip, $1, $2}' >"$WORK/known" || true
  [ -s "$WORK/known" ] || by_hand "Could not read the VM's identity."
  local s=(ssh -i "$WORK/key" -o IdentitiesOnly=yes -o UserKnownHostsFile="$WORK/known" -o GlobalKnownHostsFile=/dev/null
           -o StrictHostKeyChecking=yes -o ConnectTimeout=10 -o ServerAliveInterval=30 -o LogLevel=ERROR "root@$ip")
  "${s[@]}" -n 'cloud-init status --wait >/dev/null 2>&1; true' || by_hand "This host can't reach the VM at $ip (another VLAN?)."
  # its setup is done: take the setup disk (it has the password's hash) away and stop the VM looking for one
  "${s[@]}" -n 'touch /etc/cloud/cloud-init.disabled'
  qm disk unlink "$VMID" --idlist scsi1 --force 1 >"$WORK/log" 2>&1 || warn "the small setup disk (scsi1) is still attached; you can remove it in Proxmox"
  ok "Debian is ready"

  step "Installing the media server inside the VM"
  local rc=0
  "${s[@]}" -tt "export MS_BASE_URL='$BASE'; f=\$(mktemp) && curl -fsSL --retry 3 '$BASE/install.sh' -o \$f && bash \$f; rc=\$?; rm -f \$f; exit \$rc" </dev/tty || rc=$?
  remove_key || warn "could not remove the one-time setup key from the VM (/root/.ssh/authorized_keys)"
  [ "$rc" = 0 ] || by_hand "The installer stopped before the end (see above). Running it again continues where it left off."

  step "Your media server VM"
  say "  VM $VMID '$NAME' at $ip. It starts together with Proxmox."
  say "  Set a fixed address for it in your router (DHCP reservation for $MAC), so the address never changes."
  say "  Its own login: user '$USER_NAME' with the password you chose, in Proxmox under VM $VMID > Console."
  say "  To update, log in there and run:  sudo media-update"
  say "  To change something (add a VPN, Tailscale or Claude):  sudo bash -c \"\$(curl -fsSL $LATEST/install.sh)\""
}

main() {
  BASE="${MS_BASE_URL:-@@BASE_URL@@}"
  [[ "$BASE" =~ ^https?://[A-Za-z0-9._:/-]+$ ]] || die "MS_BASE_URL is not a web address"
  LATEST=$(sed 's#/releases/download/v[0-9.]*$#/releases/latest/download#' <<<"$BASE")
  trap cleanup EXIT; trap 'exit 130' INT; trap 'exit 143' TERM HUP
  step "Media server for Proxmox, version @@VERSION@@"
  say "  This creates one new VM and installs the media server inside it. Your other VMs are not touched."
  check_host; questions; create_vm; install_in_vm
}
main "$@"
