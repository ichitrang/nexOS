# NexOS 0.3 platform guide

Run these commands on a supported Linux system as a non-root user. If the tools are not installed, substitute `python3 src/nexops.py` for `nexops` and `python3 src/nexctl.py` for `nexctl` from the NexOS directory. The source tree may be installed into your user account with `scripts/install-local.sh` (refuses to overwrite existing installation paths). A full build is not required to use most workspace tools.

## Seven graphical screens

The existing Desktop, AI, Files, Health, Security and Developer views are joined by Platform Control. Start `make desktop` for a browser or `make native` for the GTK/WebKit window. The latter needs `python3-gi`, `gir1.2-gtk-3.0`, and `gir1.2-webkit2-4.1`. Use the browser route if the native window fails. The backend binds only to 127.0.0.1, checks Host/Origin and requires a random session token for APIs. Never share the private launcher URL; it is a capability. The graphical layer is a control center, not an independent compositor. Xfce remains responsible for actual window management and login.

## Persistent telemetry and forecasts

The monitor and graphical health endpoint collect at most one disk, memory and load sample per minute. SQLite retains a rolling 30-day window. The disk trend uses mean hourly buckets and linear regression; it only emits a projection to 90% if there are at least six hourly buckets spanning 24 hours, slope >= 0.1 percentage point/day, fit R² >= 0.5 and the projection is within 90 days. It is not a storage hardware failure detector, and changes to workloads or mounts can invalidate the projection. Power status is read from Linux sysfs when available.

```sh
nexops sample
nexops forecast
nexops power
```

## Local semantic retrieval and AI

Install and run an independently trusted Ollama service, bind it to loopback, and obtain a compatible embedding model. The actual model and model license are your responsibility. Semantic retrieval samples the first 8 KiB of up to 48 supported visible text files, with a combined maximum of 192 KiB of source bytes. It sends the query and excerpts to the explicitly authorized local model endpoint, computes cosine similarity, and returns up to 20 ranked matches. It does not persist embeddings and does not cover all file formats or whole disks. Normal full-text FTS5 search remains available without a model. A local server is trusted to handle the provided excerpts; NexOS cannot prevent that separate process from transmitting data.

```sh
nexops semantic --model YOUR_INSTALLED_EMBEDDING_MODEL --yes 'authentication design'
nexctl ask --model YOUR_INSTALLED_CHAT_MODEL 'Explain how snapshots work'
```

The assistant is advisory only. It cannot approve its own workflow or invoke arbitrary shell commands. The GUI asks before transmitting workspace excerpts.

## Approved multi-step workflows

Save a named, ordered list of up to eight operations: `status`, `index`, `recover`, `snapshot`. Review exact steps before running. Each snapshot gets a unique name; a failed step stops later steps; earlier steps are preserved. Runs are logged, but a workflow is not an all-or-nothing transaction.

```sh
nexops workflow save maintenance status snapshot index
nexops workflow list
nexops workflow run maintenance status snapshot index --yes
```

The graphical Platform Control screen exposes the same operations. There is no untrusted scheduled execution or arbitrary shell API.

## Application launch and preferences

The launcher knows a small fixed list of ordinary native applications and shows which are installed. It accepts no arbitrary executable paths or command arguments. The user must approve launches. Dark, light and contrast themes, larger root text sizing and reduced-motion preferences persist locally. The balanced/focus/battery/background profiles apply a best-effort nonnegative niceness adjustment to a new app launch. They are not global power modes, cgroup scheduling or guarantees; existing application processes may reuse an existing instance. Standard applications run with their usual Linux user permissions, not automatically in a sandbox. Use `nexctl sandbox -- COMMAND` for the explicitly separate network-isolated, read-only workspace bubblewrap recipe; it fails closed if unavailable.

```sh
nexops apps
nexops launch file-manager --yes
```

## Encrypted local vault

Requires Python cryptography. This is a small passphrase-based vault for secret strings, using AES-256-GCM authenticated encryption and scrypt (N=32768, r=8, p=1), with a new salt and nonce on each write. Private file permissions and atomic replacement are used. The terminal prompts without echo for the passphrase and new secret value. Entry names and values are not logged. Retrieval deliberately prints the secret: use a private terminal without transcript logging. Vault plaintext exists in process memory and the terminal can retain printed output. No TPM, keychain integration, memory-zeroization guarantee, recovery key or password reset is provided. Losing the passphrase means losing access. Use dummy data until reviewed. Keep an independent encrypted backup.

```sh
nexops vault set demo-account
nexops vault list
nexops vault get demo-account --reveal
nexops vault delete demo-account --yes
```

## Portable encrypted workspace transfer

Creates an authenticated encrypted archive of the dedicated workspace (including hidden files); vault, logs and indexes live outside it and are not included. Limit: 64 MiB of regular file data and 10,000 entries. No links or special files. Export refuses overwrite; import validates paths and limits, stages files, and creates a new named subdirectory, leaving current files intact. Reindex after importing. Manually move the encrypted bundle via a trusted channel and communicate the strong passphrase independently. This is not automatic synchronization, conflict resolution, or a remote execution system.

```sh
nexops transfer export "$HOME/backup.nxb" --yes
nexops transfer import "$HOME/backup.nxb" from-other-device
nexctl index
```

## Reproducible project templates

Create Python, Java or Node projects in the workspace. Supply an independently verified fully qualified OCI image reference with a real SHA-256 digest. A manifest records a fixed template command and image digest. Fetch the verified image using rootless Podman explicitly; NexOS never pulls automatically. Run in a rootless container with network disabled, read-only project mount and root filesystem, all capabilities dropped, no-new-privileges, fixed CPU/memory/process limits and a bounded temporary directory. Kernel and container security still require independent testing. Container builds and external tooling are outside the web API.

```sh
# Replace VERIFIED_IMAGE_DIGEST with the actual digest from a trusted registry.
IMAGE='docker.io/library/python@sha256:VERIFIED_IMAGE_DIGEST'
# Review and fetch your actual verified image separately before execution.
nexops project create demo --template python --image "$IMAGE"
nexops project run demo --yes
```

The placeholder is intentionally not executable until replaced with a real 64-character digest. The Java template needs a JDK image; Node needs a Node image. Rootless Podman and user namespace mappings must be available. The runner executes only the fixed template command recorded in the manifest; project code itself may still be untrusted and the container boundary is not certified.

## Signed local releases

On the disposable build host, keep private keys outside the source tree. The private Ed25519 key is a raw, unencrypted 32-byte key protected by owner-only permissions. Protect and back it up offline. Pin the public key in the build output directory **before** staging signed releases. This makes missing or invalid signatures fail closed during stage, activate, verify, resolve and rollback. Without a pinned public key the existing hash-only local mode remains available, and does not authenticate a publisher. Existing unsigned releases will not resolve after pinning. Removing or replacing the trusted public key compromises the trust policy; protect the build directory and use an independently verified key fingerprint. No automatic key rotation, remote OTA, secure boot signature chain, or anti-rollback policy is implemented.

```sh
python3 scripts/releases.py keygen "$HOME/nexos-signing.key" "$HOME/nexos-signing.pub"
python3 scripts/releases.py trust-key "$HOME/nexos-signing.pub"
make release SIGN_KEY="$HOME/nexos-signing.key"
python3 scripts/releases.py verify 0.3.0-preview
```

The signing key is never placed in the guest image by these scripts. Never include your private key in a shared ZIP.
