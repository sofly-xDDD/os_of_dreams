#!/usr/bin/env bash
set -euo pipefail
dest=${1:?Specify the staging directory}
[[ $dest == /* && $dest != / ]] || exit 2
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
install -Dm755 ood-desktop-session "$dest/usr/bin/ood-desktop-session"
install -Dm644 ood-desktop.desktop "$dest/usr/share/wayland-sessions/ood-desktop.desktop"
install -Dm644 plasmamobilerc "$dest/usr/share/os-of-dreams/desktop/plasmamobilerc"
