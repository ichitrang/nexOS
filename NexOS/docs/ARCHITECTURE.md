# Architecture — NexOS 0.3.0

NexOS is a distribution/user-space layer built on Linux, not a replacement kernel. The uploaded Linux tree is retained without changing original source bytes. VM kernel requirements are a separate configuration fragment. The live-ISO recipe uses Debian's packaged kernel instead of the uploaded release candidate.

```
Xfce session / native GTK-WebKit window / ordinary browser
                         |
                  Loopback HTTP API
        Host + Origin checks + private session token
                         |
            Unprivileged NexOS Python services
  workspace, FTS5, snapshots, local model requests, metrics
  telemetry, workflows, profiles, app launcher, project manifests
                         |
           private per-user store and Linux APIs
                         |
              Debian / systemd / Linux kernel
```

`src/desktop.py` provides the local HTTP API, guarded by a random token, same-origin checks and no arbitrary command route. `src/web/` is the responsive seven-screen interface. `src/native_shell.py` embeds it inside a GTK/WebKit window using an ephemeral web context, denies permission requests and blocks cross-origin navigation/new windows. It is not a compositor. `src/nexctl.py` implements workspace health, snapshots, recovery, FTS5 and the explicit bubblewrap wrapper. `src/platform_services.py` implements new telemetry, semantic retrieval, allowlisted workflows, preferences and project scaffolds. `src/private_data.py` contains the authenticated encrypted vault and portable transfer, exposed only by `src/nexops.py` in the terminal. No passphrases enter the web API. The API may launch only fixed known desktop binaries after confirmation, with ordinary user privileges; this is not a sandbox. Project execution is terminal-only using the explicitly restricted rootless Podman recipe.

State lives in the owner-only NexOS store (`$NEXOS_HOME` or XDG data home). Existing workspace, snapshot, index, log and tasks paths are retained; v0.3 adds preferences, workflow, telemetry SQLite and encrypted vault files. The store and file traversal defenses do not defend against a malicious same-UID process racing changes or a compromised host. UI data, index and activity history are local but not automatically encrypted at rest. Encrypt the host disk separately. The encrypted vault and transfer use AES-GCM with scrypt; cryptography dependency is mandatory for those operations. No plaintext fallback.

The optional model client targets only `127.0.0.1:11434`; proxies and redirects are blocked. The user's separately configured model service is trusted. AI is advisory; workflows are deterministic and explicitly approved. No automatic administrator commands, remote shell or distributed worker exists.

`scripts/build-kernel.sh` builds a VM-focused custom Linux kernel, `build-rootfs.sh` assembles Debian/Xfce rootfs, `install-layer.sh` installs the source layer in an offline root, `releases.py` verifies hashes and optional pinned Ed25519 signatures, and `run-vm.sh` selects the verified release for QEMU. The separate `build-iso.sh` uses Debian live-build with installer. Build dependencies are selected from signed Debian repositories at build time, so repeatable recipe does not imply bit-reproducible builds. No signed production boot-chain or remote OTA is implemented.
