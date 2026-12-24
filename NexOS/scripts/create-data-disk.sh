#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
set -euo pipefail
[[ $# -ge 1 && $# -le 2 ]] || { echo "Usage: $0 NEW_FILE [size e.g. 4G]" >&2; exit 1; }
file="$1"
[[ ! -e "$file" && ! -L "$file" ]] || { echo "Refusing to overwrite $file" >&2; exit 1; }
command -v mke2fs >/dev/null || { echo "Install e2fsprogs." >&2; exit 1; }
(umask 077; set -o noclobber; : > "$file")
trap 'rm -f -- "$file"' ERR
truncate -s "${2:-4G}" "$file"
mke2fs -q -F -t ext4 -L NEXDATA "$file"
trap - ERR
echo "Created persistent data disk $file"
