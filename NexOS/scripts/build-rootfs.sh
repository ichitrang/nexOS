#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Run on a disposable Debian Linux builder with sudo, not on a production host.
set -euo pipefail
umask 022
HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="${NEXOS_OUT:-$HERE/out}"
[[ "$EUID" -eq 0 && -n "${SUDO_UID:-}" ]] || { echo "Use sudo $0 from a non-root account." >&2; exit 1; }
[[ "$(uname -m)" == x86_64 ]] || { echo "x86_64 builder required." >&2; exit 1; }
for tool in debootstrap mke2fs systemctl chroot truncate findmnt; do
  command -v "$tool" >/dev/null || { echo "Missing $tool; see docs/BUILD.md." >&2; exit 1; }
done
mkdir -p "$OUT"
OUT="$(realpath "$OUT")"
chown "$SUDO_UID:$SUDO_GID" "$OUT"
read -rsp "Choose password for VM account nexos (at least 12 characters): " PASS
echo
[[ ${#PASS} -ge 12 && "$PASS" != *:* ]] || { echo "Password too short or contains colon." >&2; exit 1; }
read -rsp "Confirm password: " CONFIRM
echo
[[ "$PASS" == "$CONFIRM" ]] || { echo "Passwords do not match." >&2; exit 1; }
unset CONFIRM
WORK="$(mktemp -d /var/tmp/nexos-rootfs.XXXXXXXX)"
ROOT="$WORK/root"
IMAGE=""
cleanup() {
  unset PASS
  if [[ -n "$IMAGE" && -f "$IMAGE" ]]; then rm -f -- "$IMAGE"; fi
  # Refuse to traverse residual mounts. Do not unmount unrelated host mounts.
  if findmnt -rn -o TARGET | grep -q "^$WORK/"; then
    echo "Residual mounts under $WORK; inspect and clean manually." >&2
  else
    rm -rf --one-file-system -- "$WORK"
  fi
}
trap cleanup EXIT
mkdir -p "$ROOT"
debootstrap --arch=amd64 --variant=minbase \
  --include=systemd-sysv,dbus,python3,python3-cryptography,sudo,bubblewrap,iproute2,iputils-ping,ca-certificates,procps,less,nano,kmod,e2fsprogs \
  trixie "$ROOT" https://deb.debian.org/debian
# Networkd is part of systemd on some Debian releases; install split package if needed.
if ! chroot "$ROOT" test -x /usr/lib/systemd/systemd-networkd; then
  chroot "$ROOT" apt-get update
  chroot "$ROOT" apt-get install -y --no-install-recommends systemd-networkd
fi
# Xfce provides a real window manager; NexOS is its graphical control center.
# The console profile remains available for constrained builders.
PROFILE="${NEXOS_PROFILE:-desktop}"
case "$PROFILE" in
  desktop)
    printf '#!/bin/sh\nexit 101\n' > "$ROOT/usr/sbin/policy-rc.d"
    chmod 755 "$ROOT/usr/sbin/policy-rc.d"
    chroot "$ROOT" apt-get update
    chroot "$ROOT" env DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
      xserver-xorg xserver-xorg-input-libinput xfce4 xfce4-terminal lightdm lightdm-gtk-greeter \
      chromium dbus-x11 xdg-utils fonts-dejavu-core libgl1-mesa-dri \
      python3-gi gir1.2-gtk-3.0 gir1.2-webkit2-4.1 mousepad galculator
    rm -f "$ROOT/usr/sbin/policy-rc.d"
    ;;
  console) ;;
  *) echo "Invalid NEXOS_PROFILE (desktop or console)." >&2; exit 1 ;;
esac
# Optional compatibility/runtime packages, resolved from Debian repositories.
if [[ "${NEXOS_COMPAT:-0}" == 1 ]]; then
  chroot "$ROOT" apt-get update
  chroot "$ROOT" env DEBIAN_FRONTEND=noninteractive apt-get install -y podman uidmap slirp4netns fuse-overlayfs flatpak wine libreoffice
fi
"$HERE/scripts/install-layer.sh" "$ROOT" "$PROFILE"
echo nexos > "$ROOT/etc/hostname"
cat > "$ROOT/etc/hosts" <<'EOF'
127.0.0.1 localhost
127.0.1.1 nexos
::1 localhost ip6-localhost ip6-loopback
EOF
mkdir -p "$ROOT/etc/systemd/network"
cat > "$ROOT/etc/systemd/network/20-virtio.network" <<'EOF'
[Match]
Driver=virtio_net

[Network]
DHCP=ipv4
EOF
# QEMU user-mode networking's DNS address; no inbound forwarding configured.
rm -f "$ROOT/etc/resolv.conf"
printf 'nameserver 10.0.2.3\n' > "$ROOT/etc/resolv.conf"
cat > "$ROOT/etc/fstab" <<'EOF'
/dev/vda / ext4 defaults 0 1
LABEL=NEXDATA /var/lib/nexos-data ext4 defaults,nofail,x-systemd.device-timeout=3s 0 2
EOF
mkdir -p "$ROOT/var/lib/nexos-data"
# Ensure a dedicated user-owned data directory exists when a data disk is mounted.
# Default NexOS store remains in the user's private home.
cat > "$ROOT/etc/issue" <<'EOF'
NexOS 0.3.0 Extended Developer Preview
Login: nexos (the password selected by the builder)
EOF
chroot "$ROOT" useradd --uid 1000 -m -s /bin/bash -G sudo nexos
printf 'nexos:%s\n' "$PASS" | chroot "$ROOT" chpasswd
unset PASS
chroot "$ROOT" passwd -l root
systemctl --root="$ROOT" enable systemd-networkd.service serial-getty@ttyS0.service
systemctl --root="$ROOT" --global enable nexos-monitor.service
if [[ "$PROFILE" == desktop ]]; then
  systemctl --root="$ROOT" enable lightdm.service
  systemctl --root="$ROOT" set-default graphical.target
else
  systemctl --root="$ROOT" set-default multi-user.target
fi
: > "$ROOT/etc/machine-id"
rm -f "$ROOT/var/lib/dbus/machine-id"
chroot "$ROOT" apt-get clean
# Do not publish the credential-bearing image. It is generated locally.
IMAGE="$(mktemp "$OUT/.rootfs.XXXXXXXX")"
if [[ "$PROFILE" == desktop ]]; then DEFAULT_SIZE=10G; else DEFAULT_SIZE=3G; fi
truncate -s "${ROOTFS_SIZE:-$DEFAULT_SIZE}" "$IMAGE"
mke2fs -q -t ext4 -F -L NEXOS -d "$ROOT" "$IMAGE"
chown "$SUDO_UID:$SUDO_GID" "$IMAGE"
chmod 0600 "$IMAGE"
mv -f "$IMAGE" "$OUT/rootfs.ext4"
IMAGE=""
echo "Root filesystem: $OUT/rootfs.ext4"
