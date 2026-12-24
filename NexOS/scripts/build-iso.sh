#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Run ONLY on a disposable Debian 13 x86-64 build host, not on a daily machine.
set -euo pipefail
HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
[[ "$(uname -m)" == x86_64 && "$EUID" -eq 0 && -n "${SUDO_UID:-}" ]] || { echo 'Use sudo on an x86-64 disposable Debian builder.' >&2; exit 1; }
for tool in lb debootstrap xorriso mksquashfs; do command -v "$tool" >/dev/null || { echo "Missing $tool; see docs/LIVE_ISO.md." >&2; exit 1; }; done
OUT="${NEXOS_OUT:-$HERE/out}"
mkdir -p "$OUT"; OUT="$(realpath "$OUT")"
WORK="$(mktemp -d "$OUT/live-build.XXXXXXXX")"
echo "Build workspace: $WORK (keep for inspection; use lb clean on this directory if needed)."
cd "$WORK"
# The live ISO uses Debian's packaged kernel and installer, NOT the custom VM kernel.
lb config --mode debian --distribution trixie --architecture amd64 \
  --binary-image iso-hybrid --debian-installer live --debian-installer-gui true \
  --archive-areas 'main non-free-firmware' --firmware-chroot true --firmware-binary true \
  --bootloaders 'grub-pc grub-efi' --uefi-secure-boot auto --apt-secure true \
  --bootappend-live 'boot=live components username=nexos hostname=nexos' \
  --iso-volume 'NEXOS 0.3.0' --iso-publisher 'NexOS experimental developer project' --image-name nexos-live \
  --source true --source-images tar
mkdir -p config/package-lists config/includes.chroot config/hooks/live
cat > config/package-lists/nexos.list.chroot <<'EOF'
live-boot live-config live-config-systemd systemd-sysv dbus sudo
linux-image-amd64 xfce4 xfce4-terminal lightdm lightdm-gtk-greeter xserver-xorg xserver-xorg-input-libinput
chromium dbus-x11 python3 python3-cryptography python3-gi gir1.2-gtk-3.0 gir1.2-webkit2-4.1
bubblewrap ca-certificates fonts-dejavu-core mousepad galculator iproute2 procps
EOF
if [[ "${NEXOS_COMPAT:-0}" == 1 ]]; then
  echo 'podman uidmap slirp4netns fuse-overlayfs flatpak wine libreoffice' >> config/package-lists/nexos.list.chroot
fi
"$HERE/scripts/install-layer.sh" "$WORK/config/includes.chroot" desktop
cat > config/hooks/live/0900-nexos.hook.chroot <<'EOF'
#!/bin/sh
set -eu
systemctl --global enable nexos-monitor.service
systemctl enable lightdm.service
systemctl set-default graphical.target
EOF
chmod 755 config/hooks/live/0900-nexos.hook.chroot
lb build
mapfile -t images < <(find "$WORK" -maxdepth 1 -type f -name '*.iso' -print)
((${#images[@]}==1)) || { echo 'Expected exactly one ISO. Inspect build workspace.' >&2; exit 1; }
DEST="$OUT/NexOS-0.3.0-amd64-live.iso"
[[ ! -e "$DEST" && ! -L "$DEST" ]] || { echo "Output exists: $DEST. Move it before rebuilding." >&2; exit 1; }
install -m644 -o "$SUDO_UID" -g "$SUDO_GID" "${images[0]}" "$DEST"
(cd "$OUT" && sha256sum "$(basename "$DEST")" > "$(basename "$DEST").sha256")
chown "$SUDO_UID:$SUDO_GID" "$DEST.sha256"
echo "Live ISO candidate: $DEST. Not boot validated. Keep corresponding Debian source archives in $WORK if redistributing."
