#!/usr/bin/env bash
set -euo pipefail
dest=${1:?Specify the staging directory}
[[ $dest == /* && $dest != / ]] || exit 2
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
mkdir -p "$dest/usr/bin"
install -m755 ood-install "$dest/usr/bin/"
install -Dm755 ood-install-live "$dest/usr/bin/ood-install-live"
install -Dm644 ood_archinstall.py "$dest/usr/share/os-of-dreams/installer/ood_archinstall.py"
install -Dm644 ood-install-live.desktop "$dest/usr/share/applications/ood-install-live.desktop"
