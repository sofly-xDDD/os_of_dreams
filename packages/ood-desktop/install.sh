#!/usr/bin/env bash
set -euo pipefail
dest=${1:?Specify the staging directory}
[[ $dest == /* && $dest != / ]] || exit 2
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
install -Dm755 ood-desktop-session "$dest/usr/bin/ood-desktop-session"
install -Dm644 ood-desktop.desktop "$dest/usr/share/wayland-sessions/ood-desktop.desktop"
install -Dm644 plasmamobilerc "$dest/usr/share/os-of-dreams/desktop/plasmamobilerc"
install -Dm755 ood-glass-session "$dest/usr/bin/ood-glass-session"
install -Dm644 ood-glass.desktop "$dest/usr/share/wayland-sessions/ood-glass.desktop"
python3 ood-glass-assets "$dest" glass-layout.js
install -Dm755 ood-glass-control "$dest/usr/bin/ood-glass-control"
install -Dm644 ood-glass-control.desktop "$dest/usr/share/applications/ood-glass-control.desktop"
