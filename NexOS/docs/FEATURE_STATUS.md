# Original 20-feature matrix — NexOS 0.3.0

Status refers to the implementation in this source tree. Full system integration, native window, actual model inference, container/sandbox enforcement, boot and hardware acceptance testing remain deferred.

| Original capability | Delivered in source | Not completed / limitation |
|---|---|---|
| Native AI | Loopback assistant, bounded embedding retrieval, explicit consent, advisory plans | Bundled inference engine/models, actual inference validation |
| Self-healing | Corrupt-index quarantine/rebuild, supervised user monitor | General OS repair and privileged dependency recovery |
| Predictive health | Persisted 30-day telemetry, conservative disk trend | Trained hardware failure and workload forecasts |
| Semantic filesystem | FTS5 plus on-demand local embedding ranking | Whole-disk coverage, persistent vector store, broader formats |
| Zero-trust applications | Private data store, token/origin-protected APIs, explicit bubblewrap recipe | Default system-wide mandatory application policies and security validation |
| OS time machine | Workspace recovery points, pre-restore backup, local release rollback | Full system snapshots, Btrfs recovery, running-process state |
| Digital identity vault | Passphrase-encrypted secret-string CLI | TPM/passkeys/system keychain integration, security audit |
| Data transparency | NexOS activity log and controlled-operation audit | System-wide per-app file/network surveillance and tamper-proof auditing |
| Adaptive resources | New-app niceness profiles, bounded rootless project-run recipe | Scheduler/cgroup-wide policy and automatic optimization |
| Energy management | Readable battery, governor and thermal telemetry; best-effort launch profiles | Real hardware power policy and thermal tuning |
| Non-disruptive updates | Hash-verified atomic next-boot release selection; optional pinned Ed25519 signatures | Remote signed OTA, anti-rollback, livepatch, boot-chain validation |
| Application failure isolation | Explicit bubblewrap recipe, rootless Podman recipe and service supervision | Verified default isolation and complete process recovery |
| Cross-device continuity | Encrypted, non-overwriting workspace transfer | Automatic live sync, device pairing, notifications and sessions |
| Universal app compatibility | Debian/Xfce package profile, optional Wine/Flatpak/Podman/LibreOffice recipe | Verified Windows/Android compatibility, app store and macOS compatibility |
| Personal computing network | No remote execution service | Authenticated distributed workload scheduling and device trust |
| Offline-first | Core UI, file search, snapshots, workflows, vault and transfer require no network | Offline installer validation, bundled model/runtime images |
| Adaptive desktop | Seven control center views, GTK wrapper, Xfce branding, persisted preferences | Independent compositor/window manager and polished native desktop shell |
| Native automation | Named allowlisted ordered workflows, explicit approval and logs | Arbitrary task orchestration, durable scheduling and transactional compensation |
| Reproducible dev workspaces | Python/Java/Node templates, pinned OCI manifests, bounded rootless runner | Build pipelines, verified OCI runtime, full IDE and offline image bundles |
| Universal accessibility | Keyboard labels/focus, theme/contrast, larger root text, reduced motion | Full WCAG/accessibility and screen-reader audit, speech/multilingual support |

Separate installable-image recipe: Debian live-build with graphical live-installer, stock Debian kernel; not a generated or validated ISO. Original source custom-kernel VM recipe remains separate.
