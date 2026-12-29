#!/usr/bin/env bash
set -euo pipefail
dest=${1:?Specify the staging directory}
[[ $dest == /* && $dest != / ]] || exit 2
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
mkdir -p "$dest/usr/bin" "$dest/usr/share/applications" "$dest/etc/environment.d"
install -m755 ood-winrun "$dest/usr/bin/ood-winrun"
install -m755 ood-wininit "$dest/usr/bin/ood-wininit"
install -m644 ood-winrun.desktop "$dest/usr/share/applications/ood-winrun.desktop"
install -m644 90-os-of-dreams.conf "$dest/etc/environment.d/90-os-of-dreams.conf"
