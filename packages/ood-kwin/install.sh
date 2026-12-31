#!/usr/bin/env bash
set -euo pipefail
dest=${1:?Specify the staging directory}
[[ $dest == /* && $dest != / ]] || exit 2
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
effect="$dest/usr/share/kwin/effects/oodmotion"
mkdir -p "$dest/usr/bin" "$effect/contents/code" "$effect/contents/config"
install -m755 ood-kwin-apply "$dest/usr/bin/ood-kwin-apply"
install -m644 metadata.json "$effect/metadata.json"
install -m644 main.js "$effect/contents/code/main.js"
install -m644 main.xml "$effect/contents/config/main.xml"
install -Dm755 ood-refraction "$dest/usr/bin/ood-refraction"
install -Dm644 ood-refraction.desktop "$dest/etc/xdg/autostart/ood-refraction.desktop"
