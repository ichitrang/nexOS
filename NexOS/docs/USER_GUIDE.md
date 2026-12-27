# NexOS Core user guide
Version 0.3.0 developer preview

## Graphical interface

Run `make desktop` from the source directory on an existing Linux desktop, or `nexos-desktop` in the guest. See `DESKTOP_GUIDE.md` for all six views and the session security model.

## CLI and storage

Run commands as a normal user, never as root. On the VM, `nexctl` is installed
under `/usr/bin`. Outside the VM use `python3 src/nexctl.py` or run the
optional user-only installer. The store is private and initialized on demand.

```bash
nexctl init
nexctl status
nexctl monitor --once
nexctl --help
```

Default store: `$XDG_DATA_HOME/nexos` (or `~/.local/share/nexos`).
Override with `NEXOS_HOME=/absolute/private/path`. It must be owned by the
current user and have mode 0700. It contains `workspace/`, `snapshots/`,
`index.sqlite3`, `events.jsonl`, `health.json` and a lock file. Do not use
sensitive documents for initial testing. On the default disposable VM disk
these files are lost at exit. For persistent data use the separate data
disk documented in BUILD.md.

## File indexing and retrieval

```bash
# Use the workspace path printed by nexctl init.
mkdir -p "$HOME/.local/share/nexos/workspace"
printf '%s\n' 'Spring Boot OAuth authentication and role access' \
  > "$HOME/.local/share/nexos/workspace/project-notes.md"
nexctl index
nexctl search "OAuth authentication"
```

The index uses SQLite FTS5 full-text ranking, not semantic embeddings. It
reads only the configured workspace, ignores hidden files/directories and
symlinks, and indexes recognized UTF-8 text extensions up to 1 MiB each.
The workspace scan is bounded at 10,000 regular files or 512 MiB. Index
content and snippets stay local to the selected store. Rebuild after editing
files. This is not a secret scanner: non-hidden documents may still contain
confidential information. No whole-disk crawler is enabled.

### First search with sample data (temporary store)

To try search without touching your real store or documents, run the whole walkthrough in a subshell that points `NEXOS_HOME` at a temporary directory and uses a small sample file. Because it runs in a subshell, your existing `NEXOS_HOME` (if any) is left unchanged, and the temporary store is removed when the subshell exits.

```bash
(
# 1. Create a private temporary store (mode 0700, as required). Stop
# immediately if mktemp fails, so later commands never run against an
# empty or unintended path, and validate the path before deleting it.
tmp=$(mktemp -d) || { echo "mktemp failed; stopping." >&2; exit 1; }
case "$tmp" in "${TMPDIR:-/tmp}"/*) ;; *) echo "Unexpected temporary path: $tmp" >&2; exit 1 ;; esac
[ -n "$tmp" ] && [ -d "$tmp" ] || { echo "Temporary directory is missing; stopping." >&2; exit 1; }
cleanup() { case "$tmp" in "${TMPDIR:-/tmp}"/*) [ -n "$tmp" ] && [ -d "$tmp" ] && rm -rf -- "$tmp" ;; *) echo "Refusing to remove unexpected path: $tmp" >&2 ;; esac; }
trap cleanup EXIT
chmod 700 "$tmp"
export NEXOS_HOME="$tmp"
nexctl init

# 2. Add one sample document to its workspace.
mkdir -p "$NEXOS_HOME/workspace"
printf '%s\n' 'OAuth authentication uses an access token.' > "$NEXOS_HOME/workspace/project-notes.md"

# 3. Index the workspace, then search it.
nexctl index
nexctl search "OAuth authentication"
)
```

The search result should point to `project-notes.md`, showing that the sample document was indexed and matched. If it does not, re-run the block and check that the sample file is created under the temporary store's `workspace/` directory before `nexctl index` runs.

When the subshell exits, the validated temporary directory is removed automatically and your shell keeps whatever `NEXOS_HOME` it had before — there is nothing to unset. Only use sample data for a first run like this; do not copy sensitive documents into a temporary store just to test search.

## Workspace time machine

```bash
nexctl snapshot initial
# Edit a file in the workspace.
nexctl snapshots
nexctl restore initial --yes
nexctl index
```

Snapshots copy regular files and directories, including hidden files;
symlinks and special files are rejected. A restore first makes a
`before-restore-*` backup of the current workspace, then uses Linux
`renameat2(RENAME_EXCHANGE)` to atomically swap directory names. It invalidates
the derived index. If the filesystem cannot perform the swap, the command
fails rather than attempting an unsafe partial replacement. The copy is not
a filesystem-level crash-consistent snapshot. Stop applications editing
workspace files before snapshot/restore and keep independent backups.
The feature cannot recover files outside the workspace.

## Recovery and health monitor
```bash
nexctl recover
nexctl monitor --once
systemctl --user status nexos-monitor.service
journalctl --user -u nexos-monitor.service
```
`recover` checks the index and, if invalid, quarantines the old index before
rebuilding from workspace data. It does not repair the Linux kernel or
arbitrary applications. The monitor samples load, memory, root free space and
uptime. Warnings: memory available below 10%, disk free below 10%, or load
above twice the logical CPU count. Events are logged when warnings change.
The VM user systemd unit restarts the monitor after abnormal termination.
It is threshold detection, not predictive ML or hardware-failure forecasting.

## Sandboxed execution
```bash
nexctl sandbox -- /usr/bin/id
nexctl sandbox -- /usr/bin/ls /workspace
nexctl sandbox -- /usr/bin/touch /workspace/blocked.txt
```
The last command is expected to fail because the workspace is mounted
read-only. The wrapper requests isolated namespaces, a private `/tmp`,
minimal `/dev` and `/proc`, no shared network namespace, cleared environment,
read-only `/usr` and library directories, and dropped capabilities using
bubblewrap. It never falls back to unrestricted execution. Some hosts disable
unprivileged user namespaces; in that case it should refuse to run.
Actual namespace/security enforcement must be tested in the booted VM.
A sandbox can still read files intentionally mounted into it, so keep secrets
out of the mounted workspace. This is not a replacement for a hardened VM,
a seccomp policy or a security audit. No blanket sandbox is imposed on all
guest applications.

## Optional local AI
`nexctl ask` contacts only `http://127.0.0.1:11434/api/generate`, with proxy
use and redirects blocked. An Ollama-compatible service and a truly offline,
local model must be installed/configured separately by the user. No model,
runtime or model weights are included. The service may itself contact remote
systems if misconfigured; use a trusted offline service for confidentiality.

```bash
nexctl ask --model YOUR_LOCAL_MODEL "Explain why memory pressure matters."
nexctl ask --model YOUR_LOCAL_MODEL --include-health \
  "Summarize the machine's current health."
nexctl plan snapshot
```
Model output is advisory text only. It is not executed. The `plan` command
returns a fixed, allowlisted operation preview; it does not infer intent,
accept arbitrary shell commands or execute anything. The `--include-health`
flag explicitly permits sending current health telemetry to the local model.
No indexed document content is sent automatically.

## Logs, uninstall and safety
The private `events.jsonl` includes event timestamps, warning names, snapshot
names and sandbox executable names. It does not intentionally include file
bodies. Log rotation and automatic snapshot retention are not implemented.
Monitor available disk space. If you used `install-local.sh`, remove only the
installed executable (`rm ~/.local/bin/nexctl`) to uninstall it. Keep the
workspace, snapshots, and index unless you have separately backed them up and
intend to remove them. VM source and output files are independent of the
host operating system. Never use this preview for mission-critical workloads.

## Additional v0.3 commands
See PLATFORM_GUIDE.md for `nexops` workflows, forecasts, preferences, semantic retrieval, encrypted vault, encrypted transfer, project scaffolds and signed releases.
