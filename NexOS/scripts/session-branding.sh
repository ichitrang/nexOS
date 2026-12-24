#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Apply initial desktop branding once. Preserve later user customization.
set -euo pipefail
command -v xfconf-query >/dev/null || exit 0
STATE="${XDG_CONFIG_HOME:-$HOME/.config}/nexos"
mkdir -p "$STATE"
[[ ! -e "$STATE/session-branded" ]] || exit 0
# Wait briefly for Xfce to populate display-specific backdrop properties.
for _ in 1 2 3 4 5; do
  mapfile -t props < <(xfconf-query -c xfce4-desktop -l 2>/dev/null | grep -E '^/backdrop/.*/last-image$' || true)
  ((${#props[@]})) && break
  sleep 1
done
if ((${#props[@]})); then
  for p in "${props[@]}"; do xfconf-query -c xfce4-desktop -p "$p" -s /usr/share/backgrounds/nexos/wallpaper.svg; done
  touch "$STATE/session-branded"
fi
