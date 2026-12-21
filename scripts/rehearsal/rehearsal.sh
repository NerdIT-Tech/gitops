#!/usr/bin/env bash
# Build and run a Rehearsal: two nested Proxmox VE hosts and a QDevice VM on a
# private bridge of a GitHub-hosted x64 runner (CONTEXT.md, issue #53). The
# nested hosts are not Nodes. Nothing here reaches the Cluster, the Runner, or
# a secret, and the end of the job destroys everything it builds.
#
# Usage:
#   rehearsal.sh up                      Build the hosts and write the inventory.
#   rehearsal.sh inventory               Write the throwaway inventory only.
#   rehearsal.sh playbook LOG PLAYBOOK [ARGS...]
#                                        Run a playbook against the hosts with
#                                        topology.yml and switches.yml, and tee
#                                        its output to LOG.
#   rehearsal.sh assert-idempotent LOG   Fail unless every host in the last
#                                        PLAY RECAP of LOG reports changed=0.
#   rehearsal.sh interrupt LOG PID       Wait until pve01's Join batch ends in
#                                        LOG, then take pve02's link down. Fail
#                                        without a cut if the run (PID) ends
#                                        first.
#   rehearsal.sh assert-interrupted LOG STATUS
#                                        Fail unless the run that wrote LOG and
#                                        exited with STATUS stopped at Join with
#                                        pve02 unreachable.
#   rehearsal.sh link HOST up|down       Bring a host's tap interface up or down.
#   rehearsal.sh logs                    Print the tail of every console log.
#
# Environment:
#   REHEARSAL_DIR          Work directory (default: $RUNNER_TEMP/rehearsal).
#   REHEARSAL_CACHE        Download cache (default: ~/.cache/rehearsal).
#   REHEARSAL_ANSIBLE_DIR  The ansible/ directory whose group_vars the inventory
#                          loads (default: this checkout's).
set -euo pipefail

HERE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
WORK=${REHEARSAL_DIR:-${RUNNER_TEMP:-/tmp}/rehearsal}
CACHE=${REHEARSAL_CACHE:-${XDG_CACHE_HOME:-$HOME/.cache}/rehearsal}
ANSIBLE_DIR=${REHEARSAL_ANSIBLE_DIR:-$ROOT/ansible}

# The bridge. topology.yml passes the same addresses to Ansible.
BRIDGE=rhbr0
PREFIX=10.99.0
GATEWAY=$PREFIX.1
declare -A ADDRESS=([pve01]=$PREFIX.11 [pve02]=$PREFIX.12 [qdevice01]=$PREFIX.13)
declare -A MAC=([pve01]=52:54:00:99:00:11 [pve02]=52:54:00:99:00:12 [qdevice01]=52:54:00:99:00:13)
PVE_HOSTS=(pve01 pve02)
# The domain the installer writes; the hostname role replaces it with the real one.
DOMAIN=rehearsal.internal
PVE_MEMORY=4096
QDEVICE_MEMORY=1024
INSTALL_TIMEOUT=1200
BOOT_TIMEOUT=600

SSH_OPTS=(-o BatchMode=yes -o ConnectTimeout=5 -o StrictHostKeyChecking=no
  -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR)

log() { printf '[rehearsal] %s\n' "$*" >&2; }
die() { printf '::error::%s\n' "$*" >&2; exit 1; }
group() { [[ -n "${GITHUB_ACTIONS:-}" ]] && echo "::group::$*" >&2 || log "$*"; }
endgroup() { [[ -n "${GITHUB_ACTIONS:-}" ]] && echo "::endgroup::" >&2 || true; }

on() { ssh "${SSH_OPTS[@]}" -i "$WORK/id_ed25519" "root@${ADDRESS[$1]}" "${@:2}"; }

# --- inventory --------------------------------------------------------------

# The throwaway inventory has the groups of nodes.yml and qdevice.yml and the
# bridge addresses. group_vars is a link to the real one, so every variable the
# Configuration needs comes from the real files. It never uses proxmox.yml.
write_inventory() {
  local dir=$WORK/inventory
  rm -rf "$dir"
  mkdir -p "$dir/host_vars"
  ln -s "$ANSIBLE_DIR/inventory/group_vars" "$dir/group_vars"
  cat > "$dir/hosts.yml" <<EOF
---
# Written by scripts/rehearsal/rehearsal.sh. The nested hosts are not Nodes.
all:
  children:
    nodes:
      hosts:
        pve01:
          ansible_host: ${ADDRESS[pve01]}
        pve02:
          ansible_host: ${ADDRESS[pve02]}
      children:
        seed:
          hosts:
            pve01:
    qdevice:
      hosts:
        qdevice01:
          ansible_host: ${ADDRESS[qdevice01]}
EOF
  local host
  for host in "${PVE_HOSTS[@]}"; do
    cat > "$dir/host_vars/$host.yml" <<EOF
---
# Two empty virtio disks; rehearsal.sh gives them the serials zfs0 and zfs1.
zfs_layout: mirror
zfs_disks:
  - /dev/disk/by-id/virtio-zfs0
  - /dev/disk/by-id/virtio-zfs1
EOF
  done
  log "Wrote the inventory to $dir"
}

# --- downloads --------------------------------------------------------------

# fetch URL ALGORITHM SUM: download URL into the cache unless a copy with the
# pinned checksum is already there. Prints the path.
fetch() {
  local url=$1 algo=$2 sum=$3 path
  path=$CACHE/$(basename "$url")
  mkdir -p "$CACHE"
  if [[ -f $path ]] && echo "$sum  $path" | "${algo}sum" --check --status; then
    log "Cached: $(basename "$path")"
  else
    log "Downloading $url"
    curl --fail --location --silent --show-error --retry 3 -o "$path.part" "$url"
    echo "$sum  $path.part" | "${algo}sum" --check --status \
      || die "Checksum mismatch for $url. Update scripts/rehearsal/versions.env only from the publisher's checksum file."
    mv "$path.part" "$path"
  fi
  echo "$path"
}

# --- runner -----------------------------------------------------------------

prepare_runner() {
  group "Prepare the runner"
  [[ -r /dev/kvm && -w /dev/kvm ]] || die "/dev/kvm is missing or not writable. Run the KVM udev step first, on an x64 runner."
  sudo apt-get update -qq
  sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
    qemu-system-x86 qemu-utils xorriso chrony > /dev/null
  echo "nproc: $(nproc)"
  free -g
  df -h / "$WORK" "$CACHE" 2>/dev/null || df -h /
  endgroup
}

# The bridge with NAT, DNS from systemd-resolved, and time from chrony, so the
# hosts reach the package mirrors and the runner stands in for the router.
prepare_network() {
  group "Build the bridge $BRIDGE ($PREFIX.0/24)"
  local uplink host
  uplink=$(ip -o route show default | awk '{print $5; exit}')
  sudo ip link add "$BRIDGE" type bridge
  sudo ip addr add "$GATEWAY/24" dev "$BRIDGE"
  sudo ip link set "$BRIDGE" up
  for host in "${!ADDRESS[@]}"; do
    sudo ip tuntap add dev "tap-$host" mode tap user "$(id -un)"
    sudo ip link set "tap-$host" master "$BRIDGE" up
  done
  sudo sysctl -q -w net.ipv4.ip_forward=1
  # Docker sets the FORWARD policy to DROP, so accept the bridge explicitly.
  sudo iptables -I FORWARD 1 -i "$BRIDGE" -j ACCEPT
  sudo iptables -I FORWARD 1 -o "$BRIDGE" -m conntrack --ctstate RELATED,ESTABLISHED -j ACCEPT
  sudo iptables -t nat -A POSTROUTING -s "$PREFIX.0/24" -o "$uplink" -j MASQUERADE

  sudo mkdir -p /etc/systemd/resolved.conf.d
  printf '[Resolve]\nDNSStubListenerExtra=%s\n' "$GATEWAY" \
    | sudo tee /etc/systemd/resolved.conf.d/rehearsal.conf > /dev/null
  sudo systemctl restart systemd-resolved

  printf 'allow %s.0/24\nlocal stratum 10\n' "$PREFIX" \
    | sudo tee /etc/chrony/conf.d/rehearsal.conf > /dev/null
  sudo systemctl restart chrony
  endgroup
}

# --- credentials ------------------------------------------------------------

# The SSH key and the root password exist only in the work directory of this
# job. Nothing caches or uploads them.
make_credentials() {
  ssh-keygen -q -t ed25519 -N '' -C rehearsal -f "$WORK/id_ed25519"
  ROOT_PASSWORD=$(openssl rand -hex 24)
  if [[ -n "${GITHUB_ACTIONS:-}" ]]; then echo "::add-mask::$ROOT_PASSWORD"; fi
  write_env
}

write_env() {
  umask 077
  cat > "$WORK/rehearsal.env" <<EOF
export PROXMOX_ROOT_PASSWORD='$ROOT_PASSWORD'
export PROXMOX_USER='iac@pve'
export PROXMOX_TOKEN_ID='ansible'
export PROXMOX_TOKEN_SECRET='${TOKEN_SECRET:-}'
export ANSIBLE_PRIVATE_KEY_FILE='$WORK/id_ed25519'
export ANSIBLE_HOST_KEY_CHECKING=False
EOF
}

# Root keys for the nested hosts: the job key, and every key in
# ssh_public_keys, because the ssh role fails unless each one is installed.
authorized_keys() {
  cat "$WORK/id_ed25519.pub"
  python3 -c 'import sys, yaml; print("\n".join(yaml.safe_load(open(sys.argv[1]))["ssh_public_keys"]))' \
    "$ANSIBLE_DIR/vars/shared.yml"
}

# --- Proxmox VE install -----------------------------------------------------

prepare_iso() {
  group "Prepare the installer ISO"
  local iso deb assistant cfg
  iso=$(fetch "$PVE_ISO_URL" sha256 "$PVE_ISO_SHA256")
  deb=$(fetch "$PVE_ASSISTANT_URL" sha256 "$PVE_ASSISTANT_SHA256")
  dpkg-deb -x "$deb" "$WORK/assistant"
  assistant=$WORK/assistant/usr/bin/proxmox-auto-install-assistant
  "$assistant" prepare-iso "$iso" --fetch-from partition --partition-label PROXMOX-AIS \
    --output "$WORK/pve-auto.iso" --tmp "$WORK"
  # Boot the installer kernel directly, so its console reaches a log file.
  xorriso -osirrox on -indev "$WORK/pve-auto.iso" \
    -extract /boot/linux26 "$WORK/linux26" \
    -extract /boot/initrd.img "$WORK/initrd.img" \
    -extract /boot/grub/grub.cfg "$WORK/grub.cfg" 2> /dev/null
  cfg=$(awk '$1 == "linux" && /proxmox-start-auto-installer/ {
           for (i = 3; i <= NF; i++)
             if ($i !~ /^(splash|quiet|console=)/) printf "%s ", $i
           exit }' "$WORK/grub.cfg")
  [[ -n $cfg ]] || die "The prepared ISO has no automated installer entry in grub.cfg."
  KERNEL_CMDLINE="${cfg}console=ttyS0,115200"
  log "Installer command line: $KERNEL_CMDLINE"
  endgroup
}

write_answer() {
  local host=$1 dir=$WORK/$host-answer keys
  mkdir -p "$dir"
  keys=$(authorized_keys | sed 's/.*/"&"/' | paste -sd, -)
  cat > "$dir/answer.toml" <<EOF
[global]
keyboard = "en-us"
country = "us"
fqdn = "$host.$DOMAIN"
mailto = "root@$DOMAIN"
timezone = "UTC"
root-password = "$ROOT_PASSWORD"
root-ssh-keys = [$keys]
reboot-mode = "power-off"

[network]
source = "from-answer"
cidr = "${ADDRESS[$host]}/24"
gateway = "$GATEWAY"
dns = "$GATEWAY"
filter.ID_NET_NAME_MAC = "*${MAC[$host]//:/}"

[disk-setup]
filesystem = "ext4"
disk-list = ["vda"]
EOF
  "$WORK/assistant/usr/bin/proxmox-auto-install-assistant" validate-answer "$dir/answer.toml" > /dev/null
}

# qemu_args HOST MEMORY CPUS: the machine every VM shares.
qemu_args() {
  local host=$1
  # A VGA device and no nested virtualization, as proxbase boots Proxmox VE on
  # hosted runners. Without them the installed kernels reset right after GRUB.
  # The hosts run no Guests, so they need no VMX or SVM.
  printf '%s\n' -name "$host" -machine q35,accel=kvm -cpu host,vmx=off,svm=off -smp "$3" -m "$2" \
    -nodefaults -no-user-config -display none -device VGA \
    -netdev "tap,id=lan,ifname=tap-$host,script=no,downscript=no" \
    -device "virtio-net-pci,netdev=lan,mac=${MAC[$host]}" \
    -object rng-random,id=rng,filename=/dev/urandom -device virtio-rng-pci,rng=rng \
    -drive "if=none,id=root,file=$WORK/$host.qcow2,format=qcow2,cache=unsafe,discard=unmap" \
    -device virtio-blk-pci,drive=root,bootindex=1
}

install_pve() {
  local host=$1 args
  qemu-img create -q -f qcow2 "$WORK/$host.qcow2" 32G
  write_answer "$host"
  mapfile -t args < <(qemu_args "$host" "$PVE_MEMORY" 2)
  timeout "$INSTALL_TIMEOUT" qemu-system-x86_64 "${args[@]}" -no-reboot \
    -drive "if=none,id=cd,media=cdrom,readonly=on,file=$WORK/pve-auto.iso" -device ide-cd,drive=cd \
    -device qemu-xhci,id=usb \
    -drive "if=none,id=ais,format=raw,readonly=on,file.driver=vvfat,file.dir=$WORK/$host-answer,file.label=PROXMOX-AIS" \
    -device usb-storage,bus=usb.0,drive=ais,removable=on \
    -kernel "$WORK/linux26" -initrd "$WORK/initrd.img" -append "$KERNEL_CMDLINE" \
    -serial "file:$WORK/$host-install.log"
  if grep -q "Installation failed" "$WORK/$host-install.log"; then
    tail -n 30 "$WORK/$host-install.log" >&2
    die "The installer failed on $host."
  fi
}

install_all() {
  group "Install Proxmox VE on ${PVE_HOSTS[*]}"
  local host pids=() failed=0
  for host in "${PVE_HOSTS[@]}"; do
    install_pve "$host" &
    pids+=($!)
  done
  for pid in "${pids[@]}"; do wait "$pid" || failed=1; done
  ((failed == 0)) || { show_logs; die "A Proxmox VE install failed."; }
  endgroup
}

boot_pve() {
  local host=$1 args disk
  mapfile -t args < <(qemu_args "$host" "$PVE_MEMORY" 2)
  for disk in zfs0 zfs1; do
    qemu-img create -q -f qcow2 "$WORK/$host-$disk.qcow2" 4G
    args+=(-drive "if=none,id=$disk,file=$WORK/$host-$disk.qcow2,format=qcow2,cache=unsafe"
      -device "virtio-blk-pci,drive=$disk,serial=$disk")
  done
  qemu-system-x86_64 "${args[@]}" -serial "file:$WORK/$host-console.log" \
    -daemonize -pidfile "$WORK/$host.pid"
}

# --- QDevice ----------------------------------------------------------------

boot_qdevice() {
  local host=qdevice01 image seed=$WORK/qdevice01-seed args
  image=$(fetch "$QDEVICE_IMAGE_URL" sha512 "$QDEVICE_IMAGE_SHA512")
  qemu-img create -q -f qcow2 -F qcow2 -b "$image" "$WORK/$host.qcow2" 8G
  mkdir -p "$seed"
  printf 'instance-id: %s\nlocal-hostname: %s\n' "$host" "$host" > "$seed/meta-data"
  {
    printf '#cloud-config\nhostname: %s\ndisable_root: false\nssh_pwauth: false\nssh_authorized_keys:\n' "$host"
    sed 's/.*/  - "&"/' "$WORK/id_ed25519.pub"
  } > "$seed/user-data"
  cat > "$seed/network-config" <<EOF
version: 2
ethernets:
  lan:
    match:
      macaddress: "${MAC[$host]}"
    addresses: [${ADDRESS[$host]}/24]
    routes:
      - to: default
        via: $GATEWAY
    nameservers:
      addresses: [$GATEWAY]
EOF
  xorriso -as mkisofs -quiet -o "$WORK/$host-seed.iso" -V cidata -J -r "$seed"
  mapfile -t args < <(qemu_args "$host" "$QDEVICE_MEMORY" 1)
  qemu-system-x86_64 "${args[@]}" \
    -drive "if=none,id=seed,media=cdrom,readonly=on,file=$WORK/$host-seed.iso" -device ide-cd,drive=seed \
    -serial "file:$WORK/$host-console.log" -daemonize -pidfile "$WORK/$host.pid"
}

# --- after boot -------------------------------------------------------------

wait_for_ssh() {
  local host=$1 deadline=$((SECONDS + BOOT_TIMEOUT))
  until on "$host" true 2> /dev/null; do
    if (($(grep -o "Booting \`" "$WORK/$host-console.log" 2> /dev/null | wc -l) > 3)); then
      show_logs
      die "$host is in a boot loop: GRUB started its kernel more than 3 times."
    fi
    ((SECONDS < deadline)) || { show_logs; die "$host did not answer SSH within $BOOT_TIMEOUT seconds."; }
    sleep 5
  done
  log "$host answers SSH"
}

# SSH answers before the Proxmox VE services are up, and pveum fails while the
# cluster file system is not online.
wait_for_pve() {
  local host=$1
  on "$host" "timeout $BOOT_TIMEOUT sh -c 'until systemctl is-active --quiet pve-cluster pvedaemon pveproxy \
    && [ -e /etc/pve/local/pve-ssl.pem ]; do sleep 2; done'" \
    || die "The Proxmox VE services on $host did not start within $BOOT_TIMEOUT seconds."
}

# The Ansible API token, as docs/bootstrap.md describes it, on the seed. The
# other host gets the seed's /etc/pve when it joins.
make_token() {
  on pve01 pveum role add RehearsalAnsible \
    -privs Sys.Audit,Sys.Modify,Datastore.Allocate,Datastore.Audit,VM.Audit,VM.GuestAgent.Audit
  on pve01 pveum user add iac@pve
  on pve01 pveum acl modify / -user iac@pve -role RehearsalAnsible
  TOKEN_SECRET=$(on pve01 pveum user token add iac@pve ansible --privsep 1 --output-format json \
    | python3 -c 'import json, sys; print(json.load(sys.stdin)["value"])')
  if [[ -n "${GITHUB_ACTIONS:-}" ]]; then echo "::add-mask::$TOKEN_SECRET"; fi
  on pve01 pveum acl modify / -token "'iac@pve!ansible'" -role RehearsalAnsible
  write_env
}

# The QDevice Bootstrap: root on each nested host may log in to the QDevice
# host, and knows its host key (docs/runbook-cluster.md, section 4). The key
# goes to a file of its own: /etc/ssh/ssh_known_hosts links into /etc/pve,
# which creating the Cluster rewrites.
trust_qdevice() {
  local host qkey
  qkey=$(on qdevice01 cat /etc/ssh/ssh_host_ed25519_key.pub | awk '{print $1, $2}')
  for host in "${PVE_HOSTS[@]}"; do
    on "$host" 'until ls /root/.ssh/id_*.pub > /dev/null 2>&1; do sleep 2; done; cat /root/.ssh/id_*.pub' \
      | on qdevice01 'cat >> /root/.ssh/authorized_keys'
    on "$host" "echo '${ADDRESS[qdevice01]} $qkey' > /etc/ssh/rehearsal_known_hosts &&
      printf 'Host %s\\n  UserKnownHostsFile /etc/ssh/rehearsal_known_hosts\\n' '${ADDRESS[qdevice01]}' \\
        > /etc/ssh/ssh_config.d/rehearsal-qdevice.conf"
  done
}

# Cloud images ship without a package index, which an installed Debian host
# has. Wait for cloud-init, then fetch the index, so the QDevice host starts
# where a real one would.
prepare_qdevice() {
  on qdevice01 'cloud-init status --wait > /dev/null; apt-get update -qq'
}

up() {
  mkdir -p "$WORK"
  # shellcheck source=scripts/rehearsal/versions.env
  source "$HERE/versions.env"
  local started=$SECONDS host
  prepare_runner
  prepare_network
  make_credentials
  prepare_iso
  install_all
  group "Boot the hosts"
  for host in "${PVE_HOSTS[@]}"; do boot_pve "$host"; done
  boot_qdevice
  for host in "${PVE_HOSTS[@]}" qdevice01; do wait_for_ssh "$host"; done
  for host in "${PVE_HOSTS[@]}"; do wait_for_pve "$host"; done
  endgroup
  group "Bootstrap the hosts"
  make_token
  prepare_qdevice
  trust_qdevice
  endgroup
  write_inventory
  log "Built the Rehearsal in $((SECONDS - started)) seconds"
}

# --- running ----------------------------------------------------------------

playbook() {
  local logfile=$1 book=$2
  shift 2
  # shellcheck source=/dev/null
  source "$WORK/rehearsal.env"
  mkdir -p "$(dirname "$logfile")"
  ANSIBLE_CONFIG=$(cd "$(dirname "$book")" && pwd)/ansible.cfg \
    ansible-playbook -i "$WORK/inventory" "$book" \
    -e "@$HERE/topology.yml" -e "@$HERE/switches.yml" "$@" 2>&1 | tee "$logfile"
}

assert_idempotent() {
  local logfile=$1 recap changed
  recap=$(awk '/^PLAY RECAP/ { buf = ""; on = 1; next } on && NF == 0 { on = 0 } on { buf = buf $0 "\n" } END { printf "%s", buf }' "$logfile")
  [[ -n $recap ]] || { echo "No PLAY RECAP in $logfile: the run did not finish."; return 1; }
  changed=$(awk '{ for (i = 1; i <= NF; i++) if ($i ~ /^changed=/ && $i != "changed=0") print $1 }' <<< "$recap")
  if [[ -n $changed ]]; then
    echo "The rerun changed something, so a task is not idempotent. Hosts: $(echo "$changed" | paste -sd' ' -)"
    echo "::error::The rerun of site.yml reported changes on: $(echo "$changed" | paste -sd' ' -)"
    return 1
  fi
  echo "Every host reports changed=0."
}

# --- the interrupted Rehearsal ----------------------------------------------

# The plays of site.yml after Join. The interrupted run must reach none of them.
LATER_PLAYS=(ZFS QDevice Firewall)

# join_state LOG: where the run in LOG stands. Prints "ended" once pve01's Join
# batch is over (the next play header, which for serial: 1 is Join again for
# pve02), "finished" if the run ends first, and "running" otherwise.
join_state() {
  awk '
    /^PLAY \[/ { if (seen) { print "ended"; exit } join = ($0 ~ /^PLAY \[Join\]/) ; next }
    /^PLAY RECAP/ { print "finished"; exit }
    join && /: \[pve01[] ]/ { seen = 1 }
  ' "$1" 2> /dev/null | grep . || echo running
}

# The link of a nested host on the bridge. Down, the host is cut off as if its
# cable were pulled; its VM and every task keep running.
link() {
  local host=$1 state=$2
  [[ $state == up || $state == down ]] || die "Usage: $0 link HOST up|down"
  sudo ip link set "tap-$host" "$state"
  log "tap-$host is $state"
}

interrupt() {
  local logfile=$1 pid=$2 state
  while :; do
    state=$(join_state "$logfile")
    case $state in
      ended)
        link pve02 down
        return 0
        ;;
      finished)
        echo "::error::The run ended before pve01's Join batch did, so pve02 was never cut off."
        return 1
        ;;
    esac
    if ! kill -0 "$pid" 2> /dev/null; then
      # One last look: the run may have written the end just before it exited.
      [[ $(join_state "$logfile") == ended ]] && { link pve02 down; return 0; }
      echo "::error::The run stopped before pve01's Join batch ended, so pve02 was never cut off."
      return 1
    fi
    sleep 0.2
  done
}

# The first run must stop: once pve02 drops out of Join, it exits non-zero, its
# recap shows pve02 unreachable, and no task of a later play runs on pve01.
# The later plays may print their headers, gather facts, and run
# stop_on_failure, the guard that fails every host and so ends the run.
assert_interrupted() {
  local logfile=$1 status=$2 recap last leaks errors=()
  if [[ $status == 0 ]]; then
    errors+=("The run exited 0, so it did not stop when pve02 dropped out.")
  fi
  leaks=$(awk -v later="${LATER_PLAYS[*]}" '
    BEGIN { n = split(later, names, " "); for (i = 1; i <= n; i++) is_later[names[i]] = 1 }
    /^PLAY \[/ { play = $0; sub(/^PLAY \[/, "", play); sub(/\].*/, "", play); task = ""; next }
    /^TASK \[/ { task = $0; sub(/^TASK \[/, "", task); sub(/\] \**$/, "", task); next }
    !is_later[play] || task == "Gathering Facts" || task ~ /^stop_on_failure : / { next }
    /^[a-z]+: \[pve01[] ]/ || (/^included: / && / for .*pve01/) { print play ": " task }
  ' "$logfile" | sort -u)
  if [[ -n $leaks ]]; then
    while IFS= read -r line; do
      errors+=("A task after Join ran on pve01, so the run did not stop at Join: $line")
    done <<< "$leaks"
  fi
  last=$(sed -n 's/^PLAY \[\(.*\)\] .*/\1/p' "$logfile" | tail -n 1)
  if [[ $last != Join && ! " ${LATER_PLAYS[*]} " =~ " $last " ]]; then
    errors+=("The run stopped in the ${last:-first} play, before pve02's Join batch.")
  fi
  recap=$(awk '/^PLAY RECAP/ { buf = ""; on = 1; next } on && NF == 0 { on = 0 } on { buf = buf $0 "\n" } END { printf "%s", buf }' "$logfile")
  if [[ -z $recap ]]; then
    errors+=("No PLAY RECAP in $logfile: the run did not finish.")
  elif ! awk '$1 == "pve02" { for (i = 1; i <= NF; i++) if ($i ~ /^unreachable=[1-9]/) found = 1 } END { exit !found }' <<< "$recap"; then
    errors+=("The recap does not show pve02 as unreachable.")
  fi
  if ((${#errors[@]})); then
    printf '%s\n' "${errors[@]}"
    printf '::error::%s\n' "${errors[@]}"
    return 1
  fi
  echo "The run stopped at Join with pve02 unreachable (exit $status), and no task after Join ran on pve01."
}

show_logs() {
  local f
  for f in "$WORK"/*-install.log "$WORK"/*-console.log; do
    [[ -f $f ]] || continue
    echo "----- $(basename "$f") (last 40 lines)"
    # Strip the terminal escapes of GRUB's menu so the text stays readable.
    tail -n 40 "$f" | sed 's/\x1b\[[0-9;?]*[A-Za-z]//g' | tr -d '\r'
  done
}

# The Cluster state of each nested host, through root and through the API
# token that Ansible uses, so a failed run shows which view differs.
show_cluster() {
  local host
  [[ -f $WORK/rehearsal.env ]] || return 0
  # shellcheck source=/dev/null
  source "$WORK/rehearsal.env"
  for host in "${PVE_HOSTS[@]}"; do
    echo "----- $host: pvecm status"
    on "$host" pvecm status 2>&1 || true
    echo "----- $host: GET /cluster/status with the token"
    curl -sk --max-time 10 \
      -H "Authorization: PVEAPIToken=$PROXMOX_USER!$PROXMOX_TOKEN_ID=$PROXMOX_TOKEN_SECRET" \
      "https://${ADDRESS[$host]}:8006/api2/json/cluster/status" || true
    echo
  done
}

case "${1:-}" in
  up) up ;;
  inventory) mkdir -p "$WORK" && write_inventory ;;
  playbook) [[ $# -ge 3 ]] || die "Usage: $0 playbook LOG PLAYBOOK [ARGS...]"; shift; playbook "$@" ;;
  assert-idempotent) [[ $# -eq 2 ]] || die "Usage: $0 assert-idempotent LOG"; assert_idempotent "$2" ;;
  interrupt) [[ $# -eq 3 ]] || die "Usage: $0 interrupt LOG PID"; interrupt "$2" "$3" ;;
  assert-interrupted) [[ $# -eq 3 ]] || die "Usage: $0 assert-interrupted LOG STATUS"; assert_interrupted "$2" "$3" ;;
  link) [[ $# -eq 3 ]] || die "Usage: $0 link HOST up|down"; link "$2" "$3" ;;
  logs) show_logs; show_cluster ;;
  *) sed -n '2,/^set -euo/p' "$0" | sed '$d' | sed 's/^# \{0,1\}//' >&2; exit 2 ;;
esac
