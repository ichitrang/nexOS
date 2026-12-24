# NexOS graphical control center

## Launch on a regular Linux desktop

Extract the full ZIP or the overlay ZIP and enter `NexOS/`. Install Python 3 and a browser if necessary; SQLite FTS5 must be available in Python's SQLite build. Run as a normal user, not root:

```sh
make test
make desktop
# or: python3 src/desktop.py --app-window
# or: python3 src/desktop.py --no-browser
```

The server listens only on 127.0.0.1 at a randomly allocated port. If the browser does not open, copy the complete printed URL into the browser on that same Linux device. The URL contains a random session capability; do not share it. It is removed from the visible URL after loading and held in sessionStorage. A new process creates a new token. Keep the terminal process alive. Ctrl+C stops it. Never expose/forward the port to the public Internet. This is not a multiuser network service.

## Six screens

| Screen | Working controls |
|---|---|
| Desktop | Live CPU/memory/disk summary, local calendar date, persistent task checklist, app dock |
| AI Command Center | User-entered local model and prompt, opt-in health context, typed action previews |
| Intelligent File Explorer | List workspace, create files/folders, text preview/editor, build and repair full-text index, ranked search, snapshots/restore |
| Health Dashboard | Real CPU/memory/disk/network/thermal readings where available, session history chart and threshold warnings |
| Security Center | Store mode, bubblewrap availability, AI/command policy and recent NexOS activity events |
| Developer Workspace | Workspace project folders, supported text editor, status/index/recover control panel |

The UI is a control center, not a standalone Wayland compositor or full desktop shell. The VM recipe uses Xfce/X11 for window management and Chromium app mode for NexOS. No general-purpose terminal execution is exposed to the web interface. Use a Linux terminal for compilers, Git, shell and container commands. The UI does not implement all the capabilities in the earlier design mockup.

## Try an end-to-end workflow

1. Open Files. Create a folder named `my-project`.
2. Create `my-project/notes.md`, enter some text and save.
3. Build the search index, then search for a word you wrote.
4. Create a snapshot named `stable`.
5. Edit/save the text. Restore `stable` after confirming the dialog.
6. Open the file and check that the original text returned. The prior workspace has a `before-restore-*` snapshot. Reindex after restore.
7. Open Security to view recorded events, then Developer to edit a source file.

Only visible regular files inside the NexOS workspace are listed. Text editing is limited to supported UTF-8 extensions and 1 MiB, with bounded requests. File and directory names are relative paths. No arbitrary path, symlink or external filesystem browsing is permitted by the interface. The workspace and index remain local; do not index confidential documents for initial testing. Concurrent editor sessions can overwrite each other's changes; stop external writers before snapshots/restores.

## Optional local AI

Install and start a trusted Ollama-compatible service listening on `127.0.0.1:11434`, with a model already available. In AI, type its exact model name, enter a prompt, and explicitly opt in if you want the health summary included. Without a local model service, the request reports a connection error. Responses are advisory text only and never invoke a tool. No model weights or AI server are bundled. The service must itself be configured for local inference if privacy is required.

## Metrics and security limits

CPU/network rates require two samples; unavailable sensors display a dash. Metrics reflect the Linux environment where NexOS runs, not a simulated guest. The 60-sample chart is in process memory, not a long-term forecast. The security screen records NexOS operations, not all OS access or network events. Browser UI, loopback, token, content security policy, and origin validation reduce accidental exposure but are not an independently audited security boundary. A hostile same-user process, hard links, filesystem mounts, concurrent writers or compromised host remain outside the trust model. Do not use with production data.

## Guest desktop

Build and boot using `BUILD.md`. After LightDM login as `nexos`, Xfce is intended to auto-launch the NexOS Control Center. If it does not start, open a guest terminal and run `nexos-desktop` (or `nexos-desktop --no-browser` and copy its URL). Use the Xfce applications menu for native Linux apps. The actual graphical guest boot has not yet been tested.

## v0.3 additions
See PLATFORM_GUIDE.md for the new Platform Control screen, semantic retrieval, capacity forecast, and reproducible projects. Historical screenshots are v0.2 only. `make native` is the optional GTK/WebKit window; `make desktop` remains the browser route.
