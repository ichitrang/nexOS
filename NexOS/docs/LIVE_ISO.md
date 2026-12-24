# Live/installer image build recipe — NexOS 0.3

The custom-kernel VM uses the uploaded Linux source. This separate path builds a conventional Debian-based live ISO, with Xfce and NexOS services and the Debian graphical live-installer, using **Debian's packaged amd64 kernel** rather than the uploaded Linux 7.4-rc4 kernel. This avoids treating an experimental kernel with disabled modules as a general-purpose physical hardware kernel. The image is an unofficial derivative, not a Debian release. No actual ISO was built in the current environment.

Use a disposable Debian 13 x86-64 builder with sudo, internet access and generous free disk (preferably 100 GB or more, especially with corresponding source archives). Building and installing images can alter disks and system state. Do not run the installer on your main computer or a production system. Do not flash media until reviewed and tested.

```sh
sudo apt update
sudo apt install -y live-build debootstrap xorriso squashfs-tools \
  grub-pc-bin grub-efi-amd64-bin debian-archive-keyring
# From NexOS/:
make iso
```

The script creates a unique build work directory under `out/`, configures Debian live-build with signed Debian repository metadata, installs the NexOS layer, includes BIOS/UEFI GRUB targets and requests the graphical live installer. Secure Boot is set to live-build's automatic mode; successful signing/boot is not verified. No unattended partitioning or automatic host disk installation is configured. A live session can be started without installation when the build works; it is generally ephemeral unless persistence is separately configured. The Debian installer handles disk selection and user creation; do not assume installer branding, installation, login or target boot are correct until tested.

Expected output: `out/NexOS-0.3.0-amd64-live.iso` and `.sha256`. This is a candidate, not a verified image. The build work directory remains for logs, config, source archives and inspection. For failure cleanup, inspect residual mounts and use `lb clean` inside the exact work directory; never blindly delete a directory with mounts. The optional compatibility profile is `sudo env NEXOS_COMPAT=1 ./scripts/build-iso.sh`.

Debian live-build reference: https://manpages.debian.org/trixie/live-build/lb_config.1.en.html. The build requests corresponding source archives (`--source true --source-images tar`); retain these and other corresponding source/license materials if redistributing, and review all included package licenses, firmware redistribution terms and trademarks. The NexOS layer is MIT; the Linux kernel and third-party packages keep their own licenses.
