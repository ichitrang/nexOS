<div align="center">

# NexOS

**A Linux workspace where you can find a file, save a recovery point and review what runs next.**

`0.3.0 · Developer preview`  `Linux · Debian 13 target`  `NexOS code · MIT`

**[Download the live ISO · 595 MiB](https://github.com/ichitrang/nexOS/releases/download/v0.3.0-live/NexOS-0.3.0-live-amd64.iso)** · [VM setup](#try-nexos-in-a-virtual-machine) · [Source setup](#quick-start) · [First experiment](#first-experiment) · [Build the OS](#build-the-os) · [Contribute](#contribute)

</div>

NexOS is an experimental Linux-based operating system project. Its Control Center brings file search, workspace recovery, system health and guided automation together. **You can try it on an existing Linux desktop without building a kernel, installing a model or creating a cloud account.**

## Try NexOS in a virtual machine

[Download NexOS 0.3.0 for x86-64](https://github.com/ichitrang/nexOS/releases/download/v0.3.0-live/NexOS-0.3.0-live-amd64.iso) · [Release notes and checksums](https://github.com/ichitrang/nexOS/releases/tag/v0.3.0-live) · [VM screenshots (ZIP)](https://github.com/ichitrang/nexOS/releases/download/v0.3.0-live/vm-evidence.zip)

No GitHub login, source checkout or installation is required. Download the **.iso** file directly. Leave it intact.

> [!IMPORTANT]
> This experimental live session logs in automatically. **Changes disappear at shutdown.** Use sample files only. There is no installer. Keep host disks and shared folders disconnected.

1. Create a new x86-64 Linux VM. Choose Debian 64-bit if asked. On Apple Silicon in UTM, select **Emulate** and **x86_64**. Emulation can be slow.
2. Assign **2 CPUs and 4 GiB RAM**. Use standard VGA, turn off networking and skip unattended installation. No virtual hard disk is required.
3. Attach `NexOS-0.3.0-live-amd64.iso` as a virtual CD/DVD and boot from it. If the VM reports no bootable device, check the attached file and boot order.
4. Let **Start live desktop** run. Xfce should log in and launch NexOS Control Center. Look for **Local session**, then try the [workspace example](#first-experiment). If you close the window, run `nexos-desktop` in the guest terminal.
5. Log out and shut down from the Xfce menu when finished.

<details>
<summary><strong>Verify the ISO or launch with QEMU</strong></summary>

Compare your file's SHA-256 with the value below. Run the command for your host from the download directory.

```text
4cf3fc59c17da65ba2eddbd304f3a40466361433a6c5c4752589f8176d9ff4f8
```

| Host | Command |
| --- | --- |
| macOS | `shasum -a 256 NexOS-0.3.0-live-amd64.iso` |
| Linux | `sha256sum NexOS-0.3.0-live-amd64.iso` |
| Windows PowerShell | `Get-FileHash .\NexOS-0.3.0-live-amd64.iso -Algorithm SHA256` |

If QEMU is installed, launch directly from the same directory.

```sh
qemu-system-x86_64 -machine q35 -m 4096 -smp 2 -vga std -nic none -boot d -cdrom NexOS-0.3.0-live-amd64.iso
```

</details>

**Tested scope** · [QEMU BIOS and UEFI boots](https://github.com/ichitrang/nexOS/actions/runs/51609836234) reached the graphical Control Center using Debian’s packaged kernel. UTM, other hypervisors, Secure Boot, physical machines and full application behavior remain unverified. The custom kernel and installer builds are separate experiments.

## Why try NexOS?

Imagine you are about to reorganize a project. Find your notes, save a recovery point, make your changes and restore the workspace if needed. You can also save a routine that checks system status, takes a snapshot and rebuilds the index. NexOS shows the steps for your approval.

| What you want | How NexOS helps |
| --- | --- |
| Find a note without sending it to a model | Full-text search runs locally with SQLite. Optional search by meaning sends limited text excerpts to your local Ollama service with permission. |
| Undo an experiment | Restore a named workspace snapshot. NexOS saves the current workspace before replacing it. Recovery covers the workspace only. |
| Know what automation will do | Review an ordered list of allowed operations. The assistant offers advice and cannot approve its own actions. A failure stops later steps. |
| Plan for low disk space | Health tracks usage locally and estimates when the disk could reach 90% capacity once enough consistent history exists. |

The project suits Linux developers, students and people exploring local tools. If you need a tested installer or a dependable daily desktop, wait for installer and hardware validation.

<details>
<summary><strong>See the interface</strong> · Historical v0.2 screenshot</summary>

![Earlier NexOS desktop and workspace controls](NexOS/screenshots/v0.2.0/desktop.png)

This image predates the v0.3 Platform Control view. [Browse earlier screenshots](NexOS/screenshots/v0.2.0/).

</details>

## Quick start

**Choose your path.** On a graphical Debian 13 system, follow the steps below. On macOS or Windows, run them inside a Linux VM with a desktop. On a Linux machine without a display, use the terminal example below. These steps launch user-space tools and leave your boot configuration alone.

### 1. Install prerequisites

```sh
sudo apt update
sudo apt install git make bash python3 python3-cryptography nodejs
```

Other Linux distributions need equivalent packages, including Python with SQLite FTS5. Node.js is used for the JavaScript syntax check.

### 2. Get just the NexOS tools

This checkout skips the large Linux source directory. If you already cloned the full repository, open its root directory and go to step 3.

```sh
git clone --filter=blob:none --sparse https://github.com/ichitrang/nexOS.git nexos-dev
cd nexos-dev
git sparse-checkout set NexOS
```

### 3. Check and launch

Run as your regular user. This creates a fresh temporary workspace for the demo.

```sh
make check
export NEXOS_HOME="$(mktemp -d)"
make desktop
```

A browser should open. If it does not, copy the private URL printed in the terminal into a browser **on the same Linux system**. Keep the terminal running. The URL contains a session token. Never share it or expose the server to the network.

## First experiment

1. Open **Files**, enter `notes.md` and click **New file**.
2. Type `Orchid needs water on Friday.` and click **Save changes**.
3. Click **Build search index**, search for `orchid` and look for `notes.md` in the results.
4. Under **Workspace time machine**, name a snapshot `friday` and select **Create**. Change the note and save it.
5. Restore `friday` in this disposable workspace. Reopen the note to see the original sentence. Rebuild the index after edits or restores.

**For a source launch only**, press Ctrl+C in the terminal. Run `unset NEXOS_HOME` to return to the default store for future launches. The temporary directory may remain on disk. Running step 3 again starts a fresh demo.

<details>
<summary><strong>Terminal only?</strong> Try search without a browser</summary>

From the repository root after step 2, run this self-contained demo in a subshell.

```sh
(
  set -e
  NEXOS_HOME="$(mktemp -d)"
  export NEXOS_HOME
  python3 NexOS/src/nexctl.py init
  echo 'Orchid needs water on Friday.' > "$NEXOS_HOME/workspace/notes.md"
  python3 NexOS/src/nexctl.py index
  python3 NexOS/src/nexctl.py search orchid
)
```

Look for `notes.md` and `[Orchid] needs water on Friday.` in the output. The init command prints the temporary directory.

</details>

<details>
<summary><strong>Troubleshooting and optional features</strong></summary>

- **No rule to make target check** — run from the directory containing both `NexOS/` and the root `Makefile`. Check that your branch includes this guide.
- **Missing SQLite FTS5** — try the distribution’s Python with `make check PYTHON=/usr/bin/python3`. Use that same interpreter for the CLI.
- **Native window** — install the GTK and WebKit dependencies in the [platform guide](NexOS/docs/PLATFORM_GUIDE.md), then run `make -C NexOS native`. Xfce handles window management in the desktop build.
- **Local AI** — models are optional and installed separately. See [model setup and excerpt limits](NexOS/docs/PLATFORM_GUIDE.md). Full-text search works without Ollama.

</details>

## Build the OS

Use a disposable Debian 13 x86-64 builder. The live preview uses a different build script from the installer experiment.

| Target | Start here |
| --- | --- |
| Published live preview | See the [build and VM workflow](.github/workflows/live-preview.yml) and [live builder](NexOS/scripts/build-preview.sh). The release uses the tested artifact. New builds may select newer packages. |
| Custom QEMU guest | For a sparse checkout, run `git sparse-checkout add linux-master` at the root. Follow the [Linux 7.4-rc4 build guide](NexOS/docs/BUILD.md). |
| Live ISO and graphical installer | Follow the [live image recipe](NexOS/docs/LIVE_ISO.md) with Debian’s packaged kernel. Use a blank virtual disk for installer tests. |

Passing `make check` covers unit/API tests and source syntax. See [feature limits](NexOS/docs/FEATURE_STATUS.md), [architecture](NexOS/docs/ARCHITECTURE.md) and [source review](NexOS/docs/SOURCE_REVIEW.md).

## Contribute

Pick one task, share your approach in the issue and open a focused pull request. The [contribution guide](CONTRIBUTING.md) explains testing and review.

- **Documentation** · [Expand the first search example into a tested user guide walkthrough](https://github.com/ichitrang/nexOS/issues/1)
- **Linux sources** · [Trace the bundled kernel to upstream](https://github.com/ichitrang/nexOS/issues/2)
- **VM testing** · [Help reproduce live image results](https://github.com/ichitrang/nexOS/issues/3)

[Roadmap](ROADMAP.md) · [User guide](NexOS/docs/USER_GUIDE.md) · [Code of conduct](CODE_OF_CONDUCT.md) · [Report security concerns privately](SECURITY.md)

## Licensing

Original NexOS files under `NexOS/` and `START_HERE.md` use the [MIT license](NexOS/LICENSE). The root project documentation, Makefile, ignore rules and GitHub configuration use the same MIT terms. Linux retains its [own licensing](linux-master/COPYING) and individual notices. Debian packages retain their respective licenses. See [provenance](NexOS/docs/PROVENANCE.md).
