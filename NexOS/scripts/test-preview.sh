#!/bin/bash
# SPDX-License-Identifier: MIT
set -euo pipefail
cd output
sha256sum -c SHA256SUMS
cat SHA256SUMS
stat --format="%n %s bytes" *.iso
mkdir -p ../evidence
dir=$(realpath ../evidence)
accel=(-accel tcg -cpu max)

boot() (
  mode=$1
  shift
  prefix="$dir/$mode"
  sock="$RUNNER_TEMP/nexos-$mode.sock"
  if [[ -e /dev/kvm ]]; then
    sudo setfacl -m u:"$(id -un)":rw /dev/kvm || true
    accel=(-accel kvm -accel tcg -cpu max)
  fi
  qemu-system-x86_64 "${accel[@]}" -machine q35 -smp 2 -m 4096 -vga std \
    -display none -no-reboot -nic none -boot order=d -cdrom NexOS-0.3.0-live-amd64.iso \
    -serial file:"$prefix.serial" -monitor unix:"$sock",server=on,wait=off "$@" &
  pid=$!
  trap 'kill "$pid" 2>/dev/null || true; wait "$pid" || true' EXIT
  for i in $(seq 1 36); do
    sleep 6
    kill -0 "$pid"
    echo "screendump $RUNNER_TEMP/$mode.ppm" | socat -T1 - UNIX-CONNECT:"$sock" >/dev/null
    sleep 1
    convert "$RUNNER_TEMP/$mode.ppm" "$prefix.png"
    tesseract "$prefix.png" stdout --psm 11 2>/dev/null >"$prefix.txt"
    if grep -qi 'NexOS Control Center' "$prefix.txt" && grep -qi 'local session' "$prefix.txt" && grep -qi 'system pulse' "$prefix.txt"; then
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

cat > START-HERE.txt <<'TXT'
NexOS 0.3.0 | Live preview for x86-64 virtual machines

Extract the ZIP. Attach NexOS-0.3.0-live-amd64.iso as the virtual CD/DVD
of a new VM. Use 2 CPUs, 4096 MiB RAM, standard VGA, no network and no
hard drive. Start the VM. Wait for the first menu option to start automatically.
In UTM on Apple Silicon select Emulate and x86_64. Emulation may be slow.
The ISO is for a live trial only. Changes disappear on power off. The account
logs in automatically. Use sample data, never real secrets. No installer.
To reopen the window in the live session, run nexos-desktop in a terminal.
Use the Xfce Applications menu to log out and shut down.

Linux or macOS with QEMU installed:
qemu-system-x86_64 -machine q35 -m 4096 -smp 2 -vga std -nic none -boot d -cdrom NexOS-0.3.0-live-amd64.iso

Verify the download in the extracted directory:
  macOS: shasum -a 256 -c SHA256SUMS
  Linux: sha256sum -c SHA256SUMS
Source revision: see source-commit.txt at https://github.com/ichitrang/nexOS
Package inventory: packages.txt. Original license notices in /usr/share/doc.
TXT
