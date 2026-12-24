# Source provenance and licensing

Input: `linux-master.zip`
- Original archive size: 331,824,846 bytes
- SHA-256: `d38522cf9fe8814de681de23fa7fbe173cefbd22fbcc2af3c1fcc80067fd3a04`
- Entries: 103,736
- Expanded file content: 1,677,732,096 bytes
- Declared Linux version: 7.4.0-rc4 (`VERSION=7`, `PATCHLEVEL=4`, `SUBLEVEL=0`,
  `EXTRAVERSION=-rc4`)
- Kernel Makefile name: Baby Opossum Posse

The original full ZIP distribution was described as preserving all entries of the uploaded
ZIP and appending `NexOS/` and `START_HERE.md`. No original kernel entries
are intentionally modified. No external kernel source was substituted.
An upstream Git commit or cryptographic signature was not established.

Linux retains its original COPYING file, license notices, copyright and
source. The top-level kernel COPYING specifies GPL-2.0 with the Linux
syscall exception. See `linux-master/COPYING` and
`linux-master/LICENSES/`. New NexOS source and documentation use the
included MIT license. See [the source review](SOURCE_REVIEW.md) for the Git import and review scope.
Debian rootfs packages are acquired separately by the user's build and
retain their own licenses. If distributing binary images, comply with
applicable license, corresponding-source and notice obligations. No model
weights or proprietary binaries are bundled.
