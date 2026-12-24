# Contributing to NexOS

Pick one [issue](https://github.com/ichitrang/nexOS/issues) or propose a change with an observable result. Comment with your approach so others can coordinate. Discuss changes to permissions, storage formats or build inputs before starting.

1. Fork the repository and follow the [quick start](README.md) with your fork URL. Run `make check` once before editing.
2. Create a topic branch with `git switch -c docs/search-example` or a name matching your task.
3. Keep each patch focused. Python services live in `NexOS/src/`, browser assets in `NexOS/src/web/`, tests in `NexOS/tests/` and build scripts in `NexOS/scripts/`. Keep Linux imports separate from user-space changes.
4. Add a regression test for behavior changes. Run `make check` at the root. It runs unit/API tests, Bash parsing, Python compilation and JavaScript syntax checks. For UI work with Playwright and Chromium installed, run `NEXOS_SCREENSHOTS="$(mktemp -d)" make -C NexOS browser-test`. Set CHROMIUM to the executable path if necessary.
5. Review `git diff --check` and `git diff --cached` after staging only intended files. Exclude private URLs, data, keys, image files from builds and unrelated formatting.
6. Commit, push your branch to your fork and open a pull request against `ichitrang/nexOS:main`. Link the issue, explain how to reproduce the result and identify untested paths. Use a draft while work continues.

Maintainers review scope, compatibility, test evidence and privacy before merging. Source checks cannot establish a successful boot. For VM work record the commit, host, firmware, commands and sanitized observations separately for each build path.

Submit only work you can contribute under the applicable [licensing terms](README.md#licensing). Preserve third-party attribution and document the source and version of imports. Follow the [code of conduct](CODE_OF_CONDUCT.md). Report sensitive problems [privately](SECURITY.md).
