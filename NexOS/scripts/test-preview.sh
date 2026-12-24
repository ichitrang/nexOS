#!/bin/bash
# SPDX-License-Identifier: MIT
set -euo pipefail
cd output
sha256sum -c SHA256SUMS
mkdir -p ../evidence
dir=$(realpath ../evidence)
accel=(-accel tcg -cpu max)
if [[ -r /dev/kvm && -w /dev/kvm ]]; then accel=(-accel kvm -cpu host); fi
boot() (
  mode=$1
  shift
  prefix="$dir/$mode"
  sock="$RUNNER_TEMP/nexos-$mode.sock"
  qemu-system-x86_64 "${accel[@]}" -machine q35 -smp 2 -m 4096 -vga std \
    -display none -no-reboot -nic none -boot order=d -cdrom NexOS-0.3.0-live-amd64.iso \
    -serial file:"$prefix.serial" -monitor unix:"$sock",server=on,wait=off "$@" &
  pid=$!
  trap 'kill "$pid" 2>/dev/null || true; wait "$pid" || true' EXIT
  for i in $(seq 1 72); do
    sleep 6
    kill -0 "$pid"
    echo "screendump $RUNNER_TEMP/$mode.ppm" | socat -T1 - UNIX-CONNECT:"$sock" >/dev/null
    sleep 1
    convert "$RUNNER_TEMP/$mode.ppm" "$prefix.png"
    tesseract "$prefix.png" stdout --psm 11 2>/dev/null >"$prefix.txt"
    if grep -qi 'your workspace' "$prefix.txt" && grep -Eqi 'local session|system pulse|your control' "$prefix.txt"; then
      echo "$mode NexOS graphical workspace detected (sample $i)"
      cat "$prefix.txt"
      exit 0
    fi
    tail -4 "$prefix.txt"
  done
  tail -40 "$prefix.serial" | sed -E "s/session=[^ ]+/session=REDACTED/g"
  echo "Failed to verify $mode desktop"
  exit 1
)
boot bios
cp /usr/share/OVMF/OVMF_VARS_4M.fd "$RUNNER_TEMP/vars.fd"
boot uefi -drive if=pflash,format=raw,readonly=on,file=/usr/share/OVMF/OVMF_CODE_4M.fd -drive if=pflash,format=raw,file="$RUNNER_TEMP/vars.fd"
