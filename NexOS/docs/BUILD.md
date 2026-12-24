# Build and boot NexOS Desktop 0.3.0

## 1. What this package is

This is a **source developer preview**. It includes your supplied kernel
source plus a new user-space OS layer and a build recipe targeting a QEMU
x86-64 VM. It does not include a compiled kernel, ext4 image, ISO, installer binary,
or a boot-tested desktop guest. The seven-screen local control center is implemented. A separate stock-Debian-kernel live ISO recipe is described in LIVE_ISO.md. A fully working boot still has to be demonstrated on a suitable
builder. Use only a disposable development VM; never overwrite your host OS.

The base user space is Debian 13 (trixie). The custom kernel is Linux
7.4-rc4 with `-nexos` suffix and a VM-oriented configuration. The release
candidate is intentionally retained to match your archive; it is not an LTS
or security-reviewed production kernel.

## 2. Host setup

Recommended: x86-64 Debian 13 or similar Debian-based **Linux** builder,
12 GB RAM or more, 4+ cores, 80 GB free disk, internet access to official Debian
repositories, and a normal user with sudo. The time depends on machine and
network. The scripts are not a macOS-native builder. On macOS, use an
x86-64 Linux VM (an Apple Silicon Mac needs x86 emulation or a remote x86
Linux builder). Do not run the root filesystem builder on a production host.

Install build prerequisites on a disposable Debian system:
```bash
sudo apt update
sudo apt install -y build-essential binutils bison flex bc perl python3 python3-cryptography \
  pkg-config libssl-dev libelf-dev cpio rsync kmod dwarves xz-utils zstd \
  git unzip debootstrap debian-archive-keyring e2fsprogs systemd \
  qemu-system-x86 qemu-system-gui qemu-utils bubblewrap
```

From a full Git checkout on a case-sensitive Linux filesystem, run:

```bash
cd NexOS
make test
```

For a sparse checkout, run `git sparse-checkout add linux-master` from the repository root first. Preserve executable modes and symlinks. The expected sibling folders are `NexOS/` and `linux-master/`. See [source review](SOURCE_REVIEW.md) for the import's verification status.

## 3. Build the supplied Linux kernel

```bash
JOBS=4 ./scripts/build-kernel.sh
```
This runs `x86_64_defconfig`, merges the NexOS fragment, runs `olddefconfig`,
checks required symbols, then builds `bzImage`. Output stays under
`NexOS/out/` rather than changing source files. It fails closed if required
options do not resolve. Review `out/kernel-build/.config` and build errors;
do not disable important options just to force success.

Artifacts: `out/bzImage`, `out/kernelrelease.txt`, `out/kernel-build/.config`.
The profile disables loadable modules; built-in VirtIO block/network, ext4,
serial console, namespaces and systemd prerequisites are requested. This is
not a general physical-hardware configuration.

## 4. Build the root filesystem

```bash
sudo ./scripts/build-rootfs.sh
```

Choose a unique VM login password (minimum 12 characters) when prompted. The
script uses debootstrap and signed Debian package metadata, installs a small
systemd-based root filesystem, Python, bubblewrap, and NexOS files, then
assembles a 10 GiB sparse ext4 image with Xfce, LightDM, Chromium and GTK/WebKit by default. The optional NEXOS_COMPAT=1 profile installs Podman, Flatpak, Wine and LibreOffice; increase ROOTFS_SIZE (e.g. 16G). Root login is locked; the `nexos` account
can use sudo with its selected password. No SSH server is intentionally
installed. Do not share the locally generated password-bearing image.

Output: `out/rootfs.ext4`. Its package versions are resolved from Debian
mirrors at build time; this is a repeatable build recipe, **not bit-for-bit
reproducible**. Set `ROOTFS_SIZE` (e.g. `16G`) via `sudo env ROOTFS_SIZE=16G
./scripts/build-rootfs.sh` if necessary.

If debootstrap fails, check network, keyring, package availability, space and
privileges. The temporary staging directory is cleaned on normal exit unless
mounts remain; inspect any directory the script reports. Do not blindly delete
a directory containing mounts.

## 5. Stage, activate and boot a release

```bash
python3 scripts/releases.py stage 0.3.0-preview
python3 scripts/releases.py verify 0.3.0-preview
python3 scripts/releases.py activate 0.3.0-preview
./scripts/run-vm.sh
```

The release manager copies the kernel and rootfs into
`out/releases/0.3.0-preview/`, hashes both and atomically changes the active
release metadata. Do not build and stage concurrently. Hashes protect
against accidental corruption. Optional pinned Ed25519 signatures are now
supported; see PLATFORM_GUIDE.md. No remote OTA or production boot-chain trust exists.

QEMU directly loads the selected `bzImage`, attaches a VirtIO disk and
passes `root=/dev/vda`. By default a GTK QEMU window is displayed, with a serial console in the host terminal. The guest is intended to start LightDM; log into Xfce as `nexos` and open NexOS Control Center if it does not autostart. Login `nexos`
with your password. The OS disk uses a temporary QEMU snapshot; system changes
and default-home files are discarded when QEMU exits. The guest's NIC uses
QEMU NAT without inbound port forwarding. To shut down, use
`sudo poweroff` in the guest. For serial mode (`NEXOS_DISPLAY=serial`), Ctrl+A then X exits QEMU.
Use `VM_RAM=6144 VM_CPUS=4 ./scripts/run-vm.sh` for a larger VM.

If no KVM is accessible, the script selects QEMU software emulation (slower).
A boot error is not a verified successful build. Capture the serial logs and
check the kernel config, QEMU device model and rootfs image.

## 6. Optional persistent data disk

On the host:
```bash
./scripts/create-data-disk.sh "$PWD/nexdata.ext4" 4G
NEXOS_DATA_DISK="$PWD/nexdata.ext4" ./scripts/run-vm.sh
```
In the guest, confirm the data disk is really mounted, then set up your store:
```bash
mountpoint -q /var/lib/nexos-data || { echo 'DATA DISK NOT MOUNTED'; exit 1; }
sudo install -d -m 0700 -o nexos -g nexos /var/lib/nexos-data/nexos
export NEXOS_HOME=/var/lib/nexos-data/nexos
nexctl init
systemctl --user set-environment NEXOS_HOME="$NEXOS_HOME"
systemctl --user restart nexos-monitor.service
```
Repeat the export and user-service environment configuration after reboot,
since the OS disk is disposable. Back up the data disk while the VM is off.
Use only one VM at a time per data disk.

## 7. Build a second release and roll back

After a controlled change, build both artifacts again and stage a new
unique ID:
```bash
./scripts/build-kernel.sh
sudo ./scripts/build-rootfs.sh
python3 scripts/releases.py stage 0.3.0-preview-2
python3 scripts/releases.py activate 0.3.0-preview-2
python3 scripts/releases.py status
./scripts/run-vm.sh
```
To select the previous verified bundle (power off the running VM first):
```bash
python3 scripts/releases.py rollback
./scripts/run-vm.sh
```
This switches the entire **next VM boot** to the prior kernel/rootfs.
It does not roll back the optional data disk, external systems, or an already
running kernel.

## 8. Local tool development without a VM

On a current Linux installation:
```bash
python3 src/nexctl.py init
python3 src/nexctl.py status
make test
make desktop
# Optional user-only CLI installation
./scripts/install-local.sh
export PATH="$HOME/.local/bin:$PATH"
nexctl --help
```
The local installer refuses to overwrite an existing `nexctl` and does not
install any kernel or root-level service.

## 9. Build acceptance gates (not yet passed)
1. Kernel compiles and resolves all required config values.
2. Rootfs build succeeds using signed Debian repositories.
3. QEMU reaches login; `uname -r` displays the `-nexos` suffix.
4. `nexctl --version`, `nexctl status`, `nexctl index` run in the guest.
5. `systemctl --user status nexos-monitor.service` shows active supervision.
6. Snapshot/restore and persistent disk work across poweroff/reboot.
7. Real bubblewrap isolation and no network access are tested in-guest.
8. New release boot and rollback boot both succeed.
9. Review dependencies, security, licensing and recovery before any broader
deployment. Graphical login, the desktop auto-launch, real hardware support and physical installation remain unverified.

## 10. Desktop profile and launch

The default graphical rootfs profile installs Xfce/X11, LightDM and Chromium from signed Debian repository metadata. The VM graphics profile requests built-in Bochs DRM and PS/2 input. For a console-only build, run `sudo env NEXOS_PROFILE=console ./scripts/build-rootfs.sh` and launch with `NEXOS_DISPLAY=serial ./scripts/run-vm.sh`. For GUI mode ensure `qemu-system-gui` is installed and a display is available. The graphical package list, kernel configuration dependency resolution, LightDM login and browser sandbox are unverified in an actual guest.

On the guest, `nexos-desktop` launches the local control center in a native GTK/WebKit window. For a browser fallback, run `python3 /usr/lib/nexos/desktop.py --app-window`. To see the graphical frontend today on an existing Linux desktop without building the kernel, use `make desktop`. See `DESKTOP_GUIDE.md`.
