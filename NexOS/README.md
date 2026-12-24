# NexOS 0.3.0 — Extended Developer Preview

NexOS is an experimental, Linux-based operating system source distribution. This release extends the previous local graphical control center to seven screens, implements a native GTK/WebKit window recipe, local semantic retrieval, approved workflows, persistent health trends, application launch profiles, an encrypted credential vault, encrypted portable workspace transfers, digest-pinned project templates and signed local release selection. It retains the supplied Linux 7.4-rc4 source without changing original kernel files.

**This is a source release, not a compiled or boot-verified operating system.** Full boot, native desktop integration, installer, sandbox, actual local AI inference and physical hardware validation are deferred. Do not install it on your main computer or use irreplaceable data. No remote/cloud service is required for ordinary local functions. Do not expose the local web API to a network.

## Start here

- `../START_HERE.md` (or the separate START-HERE download): package layout and quick start.
- `docs/BUILD.md`: custom uploaded-kernel VM build.
- `docs/LIVE_ISO.md`: separate live image and graphical Debian installer recipe, using Debian's packaged kernel.
- `docs/PLATFORM_GUIDE.md`: new feature commands, security boundaries and requirements.
- `docs/FEATURE_STATUS.md`: precise status of the original 20 features.
- `docs/VALIDATION.md`: completed source-level checks and deferred acceptance gates.
- `docs/ARCHITECTURE.md`: current component boundaries.

## Access the local interface on Linux

From this directory, as a regular user with Python 3 and SQLite FTS5:

```sh
make desktop
```

The launcher prints a private local session URL. The optional native GTK mode is `make native` (requires GTK3/WebKit2 introspection packages). For encrypted tools and signed releases install `python3-cryptography`. For semantic search/inference start your own local Ollama service on 127.0.0.1:11434 and install appropriate models manually. No models are bundled. `make test` is an optional source-level check.

## Build variants

- **Custom-kernel VM:** `make kernel`, `make rootfs`, `make release`, `make vm` (see docs first). Requires the sibling `linux-master/` source tree. Default root filesystem is 10 GiB. Use `NEXOS_COMPAT=1` for optional Wine, Flatpak, Podman and LibreOffice packages; increase root filesystem size.
- **Live/installer image:** `make iso` on a disposable Debian 13 builder. Uses the stock Debian kernel and graphical live-installer, not the custom Linux release-candidate kernel. Output is a build candidate until tested.

Neither build has been executed in this environment. Existing v0.2 screenshots and results are preserved only as historical material; v0.3 has not received graphical acceptance testing.
