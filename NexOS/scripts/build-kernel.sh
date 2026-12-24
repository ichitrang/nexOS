#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
set -euo pipefail
HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
KERNEL="${NEXOS_KERNEL:-$(dirname "$HERE")/linux-master}"
OUT="${NEXOS_OUT:-$HERE/out}"
[[ "$(uname -m)" == x86_64 ]] || { echo "Use an x86_64 Linux build host." >&2; exit 1; }
[[ "$EUID" -ne 0 ]] || { echo "Build the kernel as a regular user." >&2; exit 1; }
for tool in gcc make ld as bison flex bc perl python3 pkg-config openssl; do
  command -v "$tool" >/dev/null || { echo "Missing build tool: $tool (see docs/BUILD.md)." >&2; exit 1; }
done
pkg-config --exists libelf openssl || { echo "Install libelf-dev and libssl-dev." >&2; exit 1; }
[[ -f "$KERNEL/Makefile" && -x "$KERNEL/scripts/kconfig/merge_config.sh" ]] || { echo "Kernel source or executable permissions missing; extract using Linux unzip." >&2; exit 1; }
mkdir -p "$OUT/kernel-build"
OUT="$(realpath "$OUT")"
BUILD="$OUT/kernel-build"
make -C "$KERNEL" O="$BUILD" ARCH=x86_64 x86_64_defconfig
"$KERNEL/scripts/kconfig/merge_config.sh" -m -O "$BUILD" "$BUILD/.config" "$HERE/config/kernel-required.config"
make -C "$KERNEL" O="$BUILD" ARCH=x86_64 olddefconfig
python3 "$HERE/scripts/check-config.py" "$BUILD/.config" "$HERE/config/kernel-required.config"
make -C "$KERNEL" O="$BUILD" ARCH=x86_64 -j"${JOBS:-$(nproc)}" bzImage
install -m 0644 "$BUILD/arch/x86/boot/bzImage" "$OUT/.bzImage.tmp"
mv -f "$OUT/.bzImage.tmp" "$OUT/bzImage"
make -s -C "$KERNEL" O="$BUILD" ARCH=x86_64 kernelrelease > "$OUT/kernelrelease.txt"
echo "Kernel artifact: $OUT/bzImage"
