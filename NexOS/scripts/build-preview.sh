#!/bin/bash
# SPDX-License-Identifier: MIT
# Run only inside the disposable Debian 13 builder defined in live-preview.yml.
set -euo pipefail
[[ $(id -u) == 0 && -f /.dockerenv && $(uname -m) == x86_64 ]]
export DEBIAN_FRONTEND=noninteractive
apt-get -o Acquire::Retries=5 update
apt-get -o Acquire::Retries=5 install -y --no-install-recommends mmdebstrap squashfs-tools xorriso grub-pc-bin grub-efi-amd64-bin grub-common mtools dosfstools ca-certificates
mkdir /build
cd /build
packages=(
  linux-image-amd64 initramfs-tools live-boot live-boot-initramfs-tools systemd-sysv
  dbus-x11 dbus-user-session libpam-systemd libpam-modules lightdm lightdm-gtk-greeter
  xserver-xorg xserver-xorg-video-all xserver-xorg-input-libinput x11-xserver-utils
  xfce4 xfce4-terminal mousepad galculator adwaita-icon-theme fonts-dejavu-core
  python3 python3-cryptography python3-gi gir1.2-gtk-3.0 gir1.2-webkit2-4.1
  libgl1-mesa-dri libglx-mesa0 librsvg2-common bubblewrap iproute2 procps ca-certificates
  network-manager network-manager-gnome xdg-user-dirs
)
mmdebstrap --aptopt="Acquire::Retries 5" --variant=minbase --include="$(IFS=,; echo "${packages[*]}")" trixie root \
 'deb https://deb.debian.org/debian trixie main' \
 'deb https://deb.debian.org/debian-security trixie-security main'
bash /src/NexOS/scripts/install-layer.sh /build/root desktop
mkdir -p root/etc/lightdm/lightdm.conf.d root/etc/xdg/xfce4/panel
cat >root/etc/lightdm/lightdm.conf.d/99-nexos.conf <<'CONF'
[Seat:*]
autologin-user=nexos
autologin-user-timeout=0
autologin-session=xfce
user-session=xfce
CONF
echo nexos >root/etc/hostname
printf '127.0.0.1 localhost\n127.0.1.1 nexos\n::1 localhost\n' >root/etc/hosts
chroot root useradd -m -s /bin/bash -G audio,video,plugdev nexos
chroot root passwd -l root
chroot root passwd -l nexos
chroot root systemctl --root=/ enable lightdm.service NetworkManager.service
chroot root systemctl --root=/ set-default graphical.target
mkdir -p root/etc/systemd/user/default.target.wants
ln -sf /usr/lib/systemd/user/nexos-monitor.service root/etc/systemd/user/default.target.wants/
test -f root/usr/share/xsessions/xfce.desktop
test -f root/usr/lib/systemd/user/nexos-monitor.service
test -x root/usr/bin/nexctl
chroot root python3 -c 'import gi,cryptography; gi.require_version("WebKit2","4.1"); from gi.repository import WebKit2'
chroot root nexctl --version
chroot root dpkg-query -W > /out/packages.txt
: >root/etc/machine-id
rm -f root/var/lib/dbus/machine-id root/var/lib/systemd/random-seed
ln -s /etc/machine-id root/var/lib/dbus/machine-id
mkdir -p iso/boot/grub iso/live
cp -L root/boot/vmlinuz-* iso/live/vmlinuz
cp -L root/boot/initrd.img-* iso/live/initrd.img
chroot root lsinitramfs /boot/"$(basename root/boot/initrd.img-*)" >init-files
grep -E "(^|/)scripts/live$" init-files
cat >iso/boot/grub/grub.cfg <<'GRUB'
set default=0
set timeout=3
menuentry "NexOS 0.3.0 - Start live desktop" {
 linux /live/vmlinuz boot=live nopersistence hostname=nexos console=tty0 console=ttyS0,115200
 initrd /live/initrd.img
}
menuentry "NexOS - Basic graphics" {
 linux /live/vmlinuz boot=live nopersistence nomodeset
 initrd /live/initrd.img
}
GRUB
mksquashfs root iso/live/filesystem.squashfs -noappend -comp zstd -b 1M -no-progress
grub-mkrescue -o /out/NexOS-0.3.0-live-amd64.iso iso -- -volid NEXOS_LIVE
cd /out
sha256sum *.iso > SHA256SUMS
sha256sum -c SHA256SUMS
