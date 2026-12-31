#!/usr/bin/env bash
set -euo pipefail
dest=${1:?Specify the staging directory}
[[ $dest == /* && $dest != / ]] || exit 2
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
# No stock wallpaper imports, all seven requested photographs remain byte-for-byte.
for index in {01..07}; do
    install -Dm644 "Dreams-$index.png" "$dest/usr/share/wallpapers/Dreams-$index.png"
done
mkdir -p "$dest/usr/share/gnome-background-properties"
python3 dreams-wallpapers.py "$dest/usr/share/gnome-background-properties/dreams.xml"
python3 dreams-icons.py "$dest/usr/share/icons/Dreams"
install -Dm644 dreams-dconf "$dest/etc/dconf/db/local.d/10-dreams-gnome"
install -Dm644 dconf-user "$dest/etc/dconf/profile/user"
# GTK style overlays are defaults for only new accounts. User settings survive.
install -Dm644 dreams-gtk.css "$dest/etc/skel/.config/gtk-3.0/gtk.css"
install -Dm644 dreams-gtk4.css "$dest/etc/skel/.config/gtk-4.0/gtk.css"
shell="$dest/usr/share/gnome-shell/extensions/dreams-shell@os-of-dreams"
install -Dm644 dreams-shell.js "$shell/extension.js"
install -Dm644 dreams-shell-metadata.json "$shell/metadata.json"
install -Dm644 dreams-shell.css "$shell/stylesheet.css"
install -Dm755 ood-gnome "$dest/usr/bin/ood-gnome"
