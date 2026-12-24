# NexOS 0.3.0 — Start here

This archive is the extended NexOS source developer preview. It is not a compiled ISO or finished production operating system. Full-system and hardware testing are deferred. You do not need to do anything now if your priority is source development rather than testing.

## Package contents

- `linux-master/` — the original uploaded Linux 7.4-rc4 repository (full-source archive only), unchanged.
- `NexOS/` — existing core, expanded seven-screen UI, new platform services, native-window recipe, build tools, tests and documentation.
- `NexOS/docs/FEATURE_STATUS.md` — exact implementation and remaining engineering gaps.
- `NexOS/docs/VALIDATION.md` — actual checks and deferred full system validation.

## Access later, without building the kernel

On an existing Linux graphical system as a regular user:

```sh
unzip NexOS-0.3.0-overlay.zip
cd NexOS
make desktop
```

Open the private session URL shown in the terminal if the browser doesn't open. Core local workspace features do not need internet. Use `make native` for the optional GTK3/WebKit2 window with the necessary introspection packages installed. For encrypted vault and transfer install `python3-cryptography`. The CLI is `python3 src/nexctl.py` and `python3 src/nexops.py` unless installed. On an Intel Mac or Windows, use an isolated Linux VM when ready; do not overwrite your existing OS.

## Build later

Read `NexOS/docs/BUILD.md` for the supplied Linux kernel VM build. The full-source ZIP is required. Read `NexOS/docs/LIVE_ISO.md` for the separate Debian-kernel live image and graphical installer recipe. Use a disposable Debian 13 x86-64 builder with appropriate dependencies and privileges. Neither build has been executed; do not attempt physical installation until the VM and installer have been validated.

## New capabilities

Persistent telemetry and disk forecast; saved, reviewed workflows; local embedding search; encrypted passphrase vault and encrypted workspace transfer; application launcher and saved appearance/accessibility profiles; pinned Python/Java/Node project templates and rootless Podman execution recipe; optional Ed25519 release signatures; native GTK window and Xfce branding; separate live/installer recipe. See `NexOS/docs/PLATFORM_GUIDE.md` for complete command and feature instructions.

## Boundaries

No guaranteed boot, independent compositor, universal app compatibility, full-device live sync, distributed execution, system-wide mandatory security policy, production OTA, or certified security. Local AI requires separately installed models. Full kernel/ISO/hardware testing remains deferred. The earlier v0.2 screenshots are historical, not proof of v0.3 graphical behavior.
