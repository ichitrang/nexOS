# Source review · 24 December 2026

Reviewed the NexOS text sources at fc1a3de, including scripts, configuration, tests and documentation. Checked selected Linux metadata. This review excludes binary screenshots, macOS metadata contents, full kernel internals, previous history and third-party packages.

## Evidence and follow-up

- A targeted text scan for common GitHub, AWS access ID, API key and private key markers returned no matches. This limited check cannot rule out other credentials. Removing Finder metadata from the current checkout leaves earlier commits intact.
- In src/desktop.py the server binds to IPv4 loopback, checks the Host and supplied Origin, and compares the API token. The printed URL includes a session secret. Browser launch and terminal logs can expose it locally. Use a private account and avoid sharing startup output. The HTTP unit test covers session and origin checks.
- The custom builder expects a sibling Linux source directory by default. Its Makefile declares 7.4.0-rc4 and COPYING identifies GPL-2.0 WITH Linux-syscall-note. The root commit references Linux tree 8da5c279b7366766e3bb6ca6351b03956eb1edee. This identifies the imported tree only. The [archive digest](PROVENANCE.md) was not recomputed and upstream equivalence remains open in [issue 2](https://github.com/ichitrang/nexOS/issues/2).
- The NexOS MIT notice remains in [LICENSE](../LICENSE). Retain Linux notices independently. Review dependency sources and redistribution terms before proposing images.
- Source checks ran locally with 33 passing tests plus shell, Python and JavaScript checks. Browser launch was blocked by a missing Chromium executable. No kernel, live image, VM boot, installer, hardware, real inference or isolation acceptance is claimed.
