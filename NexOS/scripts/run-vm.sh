#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
set -euo pipefail
HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="${NEXOS_OUT:-$HERE/out}"
command -v qemu-system-x86_64 >/dev/null || { echo "Install qemu-system-x86." >&2; exit 1; }
if [[ $# -gt 1 ]]; then echo "Usage: $0 [release-id]" >&2; exit 1; fi
if [[ $# -eq 1 ]]; then
  RELEASE="$(python3 "$HERE/scripts/releases.py" resolve --release "$1")"
else
  RELEASE="$(python3 "$HERE/scripts/releases.py" resolve)"
fi
# QEMU drive syntax uses commas as separators.
[[ "$RELEASE" != *,* && "$OUT" != *,* ]] || { echo "Build path must not contain commas." >&2; exit 1; }
ARGS=(-machine q35 -m "${VM_RAM:-4096}" -smp "${VM_CPUS:-4}"
      -kernel "$RELEASE/bzImage" -append "root=/dev/vda rootfstype=ext4 rw console=tty0 console=ttyS0 panic=10"
      -drive "file=$RELEASE/rootfs.ext4,format=raw,if=virtio,snapshot=on"
      -nic user,model=virtio-net-pci -no-reboot)
if [[ "${NEXOS_DISPLAY:-gtk}" == serial ]]; then
  ARGS+=(-nographic)
else
  ARGS+=(-display "${NEXOS_DISPLAY:-gtk}" -vga std -serial stdio)
fi
# Snapshot-on keeps the OS image unchanged. Optional data disk is persistent.
if [[ -n "${NEXOS_DATA_DISK:-}" ]]; then
  [[ -f "$NEXOS_DATA_DISK" && "$NEXOS_DATA_DISK" != *,* ]] || { echo "Invalid data disk." >&2; exit 1; }
  ARGS+=(-drive "file=$NEXOS_DATA_DISK,format=raw,if=virtio")
fi
if [[ -r /dev/kvm && -w /dev/kvm ]]; then ARGS+=(-accel kvm); else ARGS+=(-accel tcg); fi
exec qemu-system-x86_64 "${ARGS[@]}"
