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
