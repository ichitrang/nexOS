# Validation — NexOS 0.3.0

At the user's direction, full-system and hardware testing are deferred. This source release is NOT boot validated and is NOT production ready. The following lightweight development checks were run solely to avoid shipping obvious source regressions:

- 33 automated unit/API tests passed (see `test-results.txt`). They cover prior workspace/index/snapshot/API behavior, preferences, approval gates, workflow failure handling, a synthetic disk trend, pinned manifests, mocked embedding ranking, encrypted vault and transfer, malicious transfer paths, and detached signature verification.
- Python compilation, JavaScript syntax, and Bash syntax checks passed.
- Tests involving external model inference, actual graphical native window, native app launch, rootless Podman, bubblewrap namespaces, full package dependency resolution, kernel build, complete VM boot and live ISO installation were not executed. Mocked tests do not establish real isolation or real inference.
- v0.2 visual results are preserved for history, not evidence for v0.3. No new v0.3 screenshots were captured.

## Blockers and release gates

The environment lacks the required kernel compiler dependencies, debootstrap/live-build, QEMU, privileged filesystem assembly capabilities and the native GTK/WebKit guest. No compiled kernel, rootfs, live ISO or installer binary is included. A future acceptance pass must build and boot both profiles in isolated VMs, validate persistence, release rollback and signed trust, test actual namespace/container restrictions and model behavior, exercise installer against a disposable virtual disk, inspect accessibility, perform physical driver/hardware validation and independent security review. The uploaded Linux release candidate is not suitable as a production stable kernel. A maintained kernel choice is a future product decision.
