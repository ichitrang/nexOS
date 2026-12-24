# NexOS

**0.3.0 · Experimental Linux operating system · Source developer preview**

NexOS brings workspace search, recovery points, system health trends and approval-based workflows into a local Control Center. You can develop the interface and command-line tools on Linux without compiling a kernel.

**Boot and installation are unverified.** Use disposable data. There is no tested ISO here. Keep the local API on loopback and keep the session URL private.

## Try the source on Linux

On Debian 13, install Git, Make, Bash, Python 3 with SQLite FTS5, python3-cryptography and Node.js. The following sparse checkout skips the large kernel directory.

```sh
sudo apt install git make bash python3 python3-cryptography nodejs
git clone --filter=blob:none --sparse https://github.com/ichitrang/nexOS.git nexos-dev
cd nexos-dev
git sparse-checkout set NexOS
make check
```

On a graphical Linux system with a browser, run these commands as a regular user.

```sh
export NEXOS_HOME="$(mktemp -d)"
make desktop
```

Open the printed private URL if needed. Create a sample text file, index it and search for a word. Stop the server with Ctrl+C. The temporary directory can survive exit. Use `unset NEXOS_HOME` to return to the default store. On macOS or Windows use a Linux VM.

Ordinary workspace operations work locally. Semantic retrieval and inference require a separately configured local Ollama service and models. See the [platform guide](NexOS/docs/PLATFORM_GUIDE.md) and [feature limits](NexOS/docs/FEATURE_STATUS.md).

## Choose a development path

| Goal | Entry point |
| --- | --- |
| Change the UI or API | [Desktop guide](NexOS/docs/DESKTOP_GUIDE.md) and [source](NexOS/src/) |
| Explore CLI commands | [User guide](NexOS/docs/USER_GUIDE.md) |
| Build an x86-64 QEMU guest | Run `git sparse-checkout add linux-master` first, then follow the [custom kernel guide](NexOS/docs/BUILD.md) |
| Build a Debian live image | [Live ISO recipe](NexOS/docs/LIVE_ISO.md) uses Debian’s packaged kernel |
| Assess evidence | [Validation](NexOS/docs/VALIDATION.md) and [source review](NexOS/docs/SOURCE_REVIEW.md) |

Use disposable builders for image work. Never install this preview on a primary computer. The [screenshots](NexOS/screenshots/) are historical v0.2 examples.

## Contribute

Start with the [sample search walkthrough](https://github.com/ichitrang/nexOS/issues/1) or pick a [roadmap task](ROADMAP.md). Read [Contributing](CONTRIBUTING.md), the [code of conduct](CODE_OF_CONDUCT.md) and [security policy](SECURITY.md).

## Licensing

Original NexOS files under `NexOS/` and `START_HERE.md` use the [MIT license](NexOS/LICENSE). The new root project documentation, Makefile, ignore rules and GitHub configuration use the same MIT terms. Linux retains its [own licensing](linux-master/COPYING) and individual notices. Debian packages retain their respective licenses. See [provenance](NexOS/docs/PROVENANCE.md).
