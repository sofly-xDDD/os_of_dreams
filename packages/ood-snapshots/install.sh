#!/usr/bin/env bash
set -euo pipefail
dest=${1:?Specify the staging directory}
[[ $dest == /* && $dest != / ]] || exit 2
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
mkdir -p "$dest/usr/bin" "$dest/usr/share/libalpm/hooks"
install -m755 ood-snapshot "$dest/usr/bin/ood-snapshot"
install -m644 00-ood-snapshot-pre.hook 99-ood-snapshot-post.hook "$dest/usr/share/libalpm/hooks/"
