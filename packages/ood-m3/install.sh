#!/usr/bin/env bash
set -euo pipefail
dest=${1:?Specify the staging directory}
[[ $dest == /* && $dest != / ]] || exit 2
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
mkdir -p "$dest/usr/bin" "$dest/usr/share/wallpapers/OSOfDreams"
install -m755 ood-m3-apply "$dest/usr/bin/ood-m3-apply"
install -m644 Reverie.svg "$dest/usr/share/wallpapers/OSOfDreams/Reverie.svg"
