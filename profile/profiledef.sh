#!/usr/bin/env bash
# build.sh appends these overrides to the installed releng profiledef.sh.
iso_name="os_of_dreams"
iso_label="OS_OF_DREAMS"
iso_publisher="OS of Dreams"
iso_application="OS of Dreams Live"
iso_version="$(date -u +%Y.%m.%d)"
buildmodes=('iso')
arch="x86_64"
pacman_conf="pacman.conf"

# Restrict the live installer exception and do not install it onto the target.
file_permissions["/etc/sudoers.d/10-dreamer-installer"]="0:0:440"

# Faster compression and decompression than the previous XZ image.
airootfs_image_type="squashfs"
airootfs_image_tool_options=('-comp' 'zstd' '-Xcompression-level' '12' '-b' '1M')
