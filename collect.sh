#!/bin/sh
# Run on the computer you normally use for SSH.
set -eu
umask 077
target=${1:-myserver}
folder=$(CDPATH='' cd -P -- "$(dirname -- "$0")" && pwd)
draft=$(mktemp "$folder/.inventory.XXXXXX")
trap 'rm -f -- "$draft"' EXIT
trap 'exit 1' HUP INT TERM

# Use the same per-user SSH config that defines the server aliases.
ssh -T -F "$HOME/.ssh/config" -o ClearAllForwardings=yes -o ForwardAgent=no -- "$target" 'sh -s' > "$draft" <<'REMOTE'
export LC_ALL=C SYSTEMD_COLORS=0
section() {
    printf '\n## %s\n\n%s\n\n```text\n' "$1" "$2"
    shift 2
    "$@" 2>&1 || printf 'Could not complete this check with the current account.\n'
    printf '```\n'
}
overview() {
    . /etc/os-release || return 1
    printf 'Server name: %s\nOperating system: %s\nKernel: %s\nArchitecture: %s\nLogical CPUs available: %s\n' \
        "$(hostname)" "$PRETTY_NAME" "$(uname -r)" "$(uname -m)" "$(nproc)"
    if [ -r /sys/class/dmi/id/product_name ]; then
        printf 'Computer model: %s\n' "$(cat /sys/class/dmi/id/product_name)"
    fi
    lscpu | awk '/^(Model name|Thread\(s\) per core|Core\(s\) per socket):/'
    free -h
}
memory_modules() {
    udevadm info --query=property --path=/sys/class/dmi/id | awk -F= '
        /^MEMORY_DEVICE_[0-9]+_(LOCATOR|SIZE|TYPE|FORM_FACTOR|SPEED_MTS|CONFIGURED_SPEED_MTS)=/ {
            split($1, key, "_")
            label = $1
            sub(/^MEMORY_DEVICE_[0-9]+_/, "", label)
            gsub(/_/, " ", label)
            value = $2
            if (label == "SIZE") value = sprintf("%.2f GiB", $2 / 1073741824)
            if (label ~ /SPEED MTS$/) {
                sub(/ MTS$/, "", label)
                value = $2 " MT/s"
            }
            printf "Device %s  %s: %s\n", key[3], label, value
            found = 1
        }
        END { if (!found) print "Module details unavailable from udev. On the server, run sudo dmidecode --type 17." }
    '
}
printf '# Homelab server inventory\n\nCollected on %s.\n' "$(date -u '+%Y-%m-%d at %H:%M UTC')"
section "Server overview" "Ubuntu release, processor capacity and memory visible to the server." overview
section "Memory modules" "Firmware-reported device entries. Check the model-specific service guide before using an empty entry to plan an upgrade." memory_modules
section "Disks and mounts" "Disk sizes, filesystem types and where each filesystem is attached." lsblk -e 7 -o NAME,TYPE,SIZE,FSTYPE,MOUNTPOINT
section "Filesystem usage" "Space used and available on mounted filesystems." df -h -x tmpfs -x devtmpfs -x squashfs
section "Network addresses" "Interfaces and addresses assigned when this inventory was collected." ip -brief address
section "Listening ports" "Local TCP and UDP listeners. The process name appears when your account can see it." ss -lntup
section "Running services" "System services that were running when checked." systemctl list-units --type=service --state=running --no-pager --plain
section "Failed services" "System services that systemd currently marks as failed." systemctl list-units --type=service --state=failed --no-pager --plain
section "Scheduled timers" "System-level systemd timers and their most recent and next runs, when available." systemctl list-timers --all --no-pager
if command -v docker >/dev/null 2>&1; then
    section "Docker containers" "Running and stopped containers, their images, status and published ports." docker ps -a --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}'
    if docker compose version >/dev/null 2>&1; then
        section "Docker Compose projects" "Projects known to Docker Compose and their configuration file paths." docker compose ls --all
    fi
fi
if command -v podman >/dev/null 2>&1; then
    section "Podman containers" "Running and stopped containers visible to this account." podman ps -a --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}\t{{.Ports}}'
fi
printf '\n## Notes to fill in\n\n- What I use this server for: \n- Where I keep the data I care about: \n- Where backups go and when I last tested a restore: \n- Setup decisions I remember: \n'
REMOTE

report="$folder/inventory-$(date -u '+%Y%m%dT%H%M%SZ')-${draft##*.}.md"
mv -- "$draft" "$report"
printf 'Inventory saved to %s\n' "$report"
