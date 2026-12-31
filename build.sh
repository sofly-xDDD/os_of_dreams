#!/usr/bin/env bash
set -euo pipefail
die() { printf 'Ошибка: %s\n' "$*" >&2; exit 1; }
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
root="$(pwd -P)"
[[ $(uname -s) == Linux && $(uname -m) == x86_64 ]] || die 'Нужен Arch Linux x86_64'
(( EUID == 0 )) || die 'Запустите sudo ./build.sh'
[[ $# == 1 && $1 == --local-repo ]] || die 'GNOME ISO requires the signed local package build: ./build.sh --local-repo'
packages=(ood-windows ood-snapshots ood-gnome ood-gnome-extensions ood-installer ood-bottles)
for tool in mkarchiso pacman-conf sha256sum python3 unsquashfs; do command -v "$tool" >/dev/null || die "Не найден $tool"; done
base=/usr/share/archiso/configs/releng
[[ -f $base/profiledef.sh ]] || die 'Установите archiso с профилем releng'
[[ -s repo/x86_64/os_of_dreams.db && -s repo/x86_64/os_of_dreams.db.sig ]] || die 'Нет подписанной базы repo/x86_64/os_of_dreams.db'
[[ $root != *[[:space:]]* ]] || die 'Для file:// нужен путь без пробелов'
mkdir -p work out
run="$(mktemp -d "$root/work/build.XXXXXXXX")"
profile="$run/profile"
cp -a "$base" "$profile"
printf '\n' >> "$profile/profiledef.sh"
cat profile/profiledef.sh >> "$profile/profiledef.sh"
bash -n "$profile/profiledef.sh"
cp profile/pacman.conf "$profile/"
printf '\n[os_of_dreams]\nSigLevel = Required\nServer = file://%s/repo/$arch\n' "$root" >> "$profile/pacman.conf"
pacman-conf --config "$profile/pacman.conf" CacheDir
# Retain Arch's working BIOS and UEFI boot modes.
awk 'NF && $1 !~ /^#/ && !seen[$1]++ {print $1}' "$base/packages.x86_64" profile/packages.x86_64 > "$profile/packages.x86_64"
for package in "${packages[@]}"; do grep -Fxq "$package" "$profile/packages.x86_64" || printf '%s\n' "$package" >> "$profile/packages.x86_64"; done
fs="$profile/airootfs"
cp -a profile/airootfs/. "$fs/"
# Embed signed local packages, no private keys and no debug archives.
install_repo="$fs/usr/share/os-of-dreams/install-repo"
mkdir -p "$install_repo"
for package in "${packages[@]}"; do
    shopt -s nullglob
    matches=(repo/x86_64/"$package"-[0-9]*.pkg.tar.zst)
    [[ ${#matches[@]} == 1 && -s "${matches[0]}.sig" ]] || die "Нет однозначного подписанного пакета $package"
    cp "${matches[0]}" "${matches[0]}.sig" "$install_repo/"
done
cp repo/x86_64/{public.gpg,fingerprint} "$install_repo/"
awk 'NF && $1 !~ /^#/ {print $1}' profile/packages.x86_64 |
    grep -vxE 'base|linux|linux-firmware|archlinux-keyring|arch-install-scripts|mkinitcpio|archinstall' > "$install_repo/install-packages.txt"
# Live account, autostart and permissions are only included in this boot image.
units="$fs/etc/systemd/system"
find "$units" -type l \( -name 'systemd-networkd*' -o -name 'iwd.service' -o -name 'ModemManager.service' -o -name 'sshd.service' \) -delete
mkdir -p "$units/multi-user.target.wants" "$units/graphical.target.wants"
ln -sfn /usr/lib/systemd/system/NetworkManager.service "$units/multi-user.target.wants/"
ln -sfn ../dreamer.service "$units/graphical.target.wants/dreamer.service"
ln -sfn /usr/lib/systemd/system/gdm.service "$units/display-manager.service"
ln -sfn /usr/lib/systemd/system/graphical.target "$units/default.target"
mkarchiso -v -m iso -C "$profile/pacman.conf" -w "$run/work" -o "$run/out" "$profile"
# Verify real compressed contents and exact wallpaper bytes.
unsquashfs -no-progress -d "$run/wallpaper-audit" "$run/work/iso/arch/x86_64/airootfs.sfs" usr/share/wallpapers >/dev/null
python3 - "$root/packages/ood-gnome" "$run/wallpaper-audit/usr/share/wallpapers" <<'PY_AUDIT'
import hashlib
from pathlib import Path
import sys
source, installed = map(Path, sys.argv[1:])
expected = {f"Dreams-{i:02}.png" for i in range(1, 8)}
actual = {str(p.relative_to(installed)) for p in installed.rglob("*") if p.is_file() or p.is_symlink()}
if actual != expected:
    raise SystemExit(f"Unexpected wallpaper inventory: {actual ^ expected}")
for name in expected:
    if (installed / name).is_symlink() or hashlib.sha256((installed / name).read_bytes()).digest() != hashlib.sha256((source / name).read_bytes()).digest():
        raise SystemExit(f"Wallpaper digest mismatch: {name}")
print("Wallpaper audit: exactly seven original PNG images, SHA-256 verified")
PY_AUDIT
# Audit actual ISO package list before deliverable export.
pkglist="$run/work/iso/arch/pkglist.x86_64.txt"
for pkg in "${packages[@]}"; do awk -v name="$pkg" '$1 == name {print; found=1} END {exit !found}' "$pkglist"; done
if grep -E '^(plasma[^ ]*|kwin[^ ]*|sddm|kde-gtk-config|ood-refraction|ood-desktop|ood-kwin|ood-m3) ' "$pkglist"; then
    die 'Forbidden Plasma package present in GNOME-only ISO'
fi
cd "$run/out"
shopt -s nullglob
images=(os_of_dreams-*.iso)
(( ${#images[@]} == 1 )) || die 'Ожидался один образ OS of Dreams'
iso=${images[0]}
[[ -s $iso ]] || die 'Пустой ISO'
sha256sum "$iso" > "$iso.sha256"
mv -- "$iso" "$iso.sha256" "$root/out/"
printf 'Готово: %s/out/%s\n' "$root" "$iso"
