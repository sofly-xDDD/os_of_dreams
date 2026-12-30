#!/usr/bin/env bash
set -euo pipefail
dest=${1:?Specify the staging directory}
[[ $dest == /* && $dest != / ]] || exit 2
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
mkdir -p "$dest/usr/bin" "$dest/usr/share/wallpapers"
install -m755 ood-m3-apply "$dest/usr/bin/ood-m3-apply"
for index in {01..07}; do
    install -m644 "Dreams-$index.png" "$dest/usr/share/wallpapers/Dreams-$index.png"
done
