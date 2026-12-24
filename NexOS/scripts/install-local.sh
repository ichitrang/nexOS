#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
set -euo pipefail
HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
[[ "$(uname -s)" == Linux && "$EUID" -ne 0 ]] || { echo 'Run as a regular Linux user.' >&2; exit 1; }
command -v python3 >/dev/null
DEST="${XDG_DATA_HOME:-$HOME/.local/share}/nexos-program"
for target in "$DEST" "$HOME/.local/bin/nexctl" "$HOME/.local/bin/nexops" "$HOME/.local/bin/nexos-desktop"; do
  [[ ! -e "$target" && ! -L "$target" ]] || { echo "Existing path $target; back up and remove it manually before installing." >&2; exit 1; }
done
mkdir -p "$DEST" "$HOME/.local/bin"
cp -a "$HERE/src/." "$DEST/"
for tool in nexctl nexops desktop; do
  name="$tool"; [[ "$tool" != desktop ]] || name=nexos-desktop
  # Shell expands the environment at execution time, not arbitrary text from the repository.
  printf '#!/bin/sh\nexec python3 "${XDG_DATA_HOME:-$HOME/.local/share}/nexos-program/%s.py" "$@"\n' "$tool" > "$HOME/.local/bin/$name"
  chmod 755 "$HOME/.local/bin/$name"
done
"$HOME/.local/bin/nexctl" init
