#!/bin/sh
set -eu
printf '%s\n' '== DualShare XN USB-only central host preflight =='
for cmd in python3 findmnt blkid lsblk; do
  command -v "$cmd" >/dev/null || { echo "Missing $cmd" >&2; exit 1; }
done
printf '\nController USB serial adapters:\n'
ls -l /dev/serial/by-id 2>/dev/null || true
printf '\nBlock devices; choose your actual U disk by UUID, never format automatically:\n'
lsblk -o NAME,SIZE,TYPE,FSTYPE,UUID,MOUNTPOINTS
printf '\nNetwork interfaces; network services should be disabled for strict-offline profile:\n'
ls /sys/class/net 2>/dev/null || true
printf '\nThis script does NOT modify disks, mounts, radios or interfaces.\n'
