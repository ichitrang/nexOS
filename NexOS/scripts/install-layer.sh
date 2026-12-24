#!/usr/bin/env bash
# SPDX-License-Identifier: MIT
# Populate an offline root directory, never the running host.
set -euo pipefail
HERE="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
ROOT="$(realpath -e -- "${1:?Usage: install-layer.sh ROOT_DIRECTORY [desktop|console]}")"
PROFILE="${2:-desktop}"
[[ "$ROOT" != / && -d "$ROOT" ]] || { echo 'Refusing to install into host root.' >&2; exit 1; }
case "$PROFILE" in desktop|console) ;; *) exit 1;; esac
for f in nexctl desktop platform_services private_data nexops native_shell; do
  install -Dm644 "$HERE/src/$f.py" "$ROOT/usr/lib/nexos/$f.py"
done
mkdir -p "$ROOT/usr/lib/nexos/web" "$ROOT/usr/bin" "$ROOT/usr/share/doc/nexos"
cp -a "$HERE/src/web/." "$ROOT/usr/lib/nexos/web/"
for tool in nexctl nexops; do
  printf '#!/bin/sh\nexec python3 /usr/lib/nexos/%s.py "$@"\n' "$tool" > "$ROOT/usr/bin/$tool"
  chmod 755 "$ROOT/usr/bin/$tool"
done
cat > "$ROOT/usr/bin/nexos-desktop" <<'EOF'
#!/bin/sh
export BROWSER=chromium
exec python3 /usr/lib/nexos/desktop.py --native "$@"
EOF
chmod 755 "$ROOT/usr/bin/nexos-desktop"
install -Dm644 "$HERE/config/nexos-desktop.desktop" "$ROOT/usr/share/applications/nexos-desktop.desktop"
install -Dm644 "$HERE/systemd/nexos-monitor.service" "$ROOT/usr/lib/systemd/user/nexos-monitor.service"
if [[ "$PROFILE" == desktop ]]; then
  install -Dm644 "$HERE/config/nexos-desktop.desktop" "$ROOT/etc/xdg/autostart/nexos-desktop.desktop"
  install -Dm644 "$HERE/src/web/wallpaper.svg" "$ROOT/usr/share/backgrounds/nexos/wallpaper.svg"
  install -Dm644 "$HERE/config/nexos-session.desktop" "$ROOT/etc/xdg/autostart/nexos-session.desktop"
  install -Dm755 "$HERE/scripts/session-branding.sh" "$ROOT/usr/bin/nexos-session-branding"
fi
for doc in "$HERE"/docs/*.md; do install -m644 "$doc" "$ROOT/usr/share/doc/nexos/"; done
install -m644 "$HERE/LICENSE" "$ROOT/usr/share/doc/nexos/"
mkdir -p "$ROOT/etc"
# Debian's /etc/os-release is normally a symlink; replace it locally rather than following it.
rm -f "$ROOT/etc/os-release"
cat > "$ROOT/etc/os-release" <<'EOF'
NAME="NexOS"
PRETTY_NAME="NexOS 0.3.0 (Extended Developer Preview)"
ID=nexos
ID_LIKE=debian
VERSION_ID="0.3.0"
VERSION_CODENAME=trixie
EOF
