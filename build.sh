#!/usr/bin/env bash
set -euo pipefail

die() { printf 'Ошибка: %s\n' "$*" >&2; exit 1; }
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
root="$(pwd -P)"
[[ $(uname -s) == Linux && $(uname -m) == x86_64 ]] || die 'Нужен Arch Linux x86_64'
(( EUID == 0 )) || die 'Запустите sudo ./build.sh'
for tool in mkarchiso pacman-conf sha256sum python3 unsquashfs; do
    command -v "$tool" >/dev/null || die "Не найден $tool"
done

packages=(ood-windows ood-m3 ood-kwin ood-installer ood-snapshots ood-desktop)
[[ $# == 0 || ( $# == 1 && $1 == --local-repo ) ]] || die 'Использование: ./build.sh [--local-repo]'
if (( $# )); then packages+=(ood-refraction); fi
base=/usr/share/archiso/configs/releng
[[ -f $base/profiledef.sh ]] || die 'Установите archiso с профилем releng'
mkdir -p work out
run="$(mktemp -d "$root/work/build.XXXXXXXX")"
profile="$run/profile"
printf 'Каталог сборки: %s\n' "$run"
cp -a "$base" "$profile"
printf '\n' >> "$profile/profiledef.sh"
cat profile/profiledef.sh >> "$profile/profiledef.sh"
bash -n "$profile/profiledef.sh"
cp profile/pacman.conf "$profile/"
if (( $# )); then
    [[ -s repo/x86_64/os_of_dreams.db && -s repo/x86_64/os_of_dreams.db.sig ]] ||
        die 'Нет подписанной базы repo/x86_64/os_of_dreams.db'
    [[ $root != *[[:space:]]* ]] || die 'Для file:// нужен путь без пробелов'
    printf '\n[os_of_dreams]\nSigLevel = Required\nServer = file://%s/repo/$arch\n' \
        "$root" >> "$profile/pacman.conf"
fi
pacman-conf --config "$profile/pacman.conf" CacheDir
# Keep the boot dependencies of the installed archiso release.
awk 'NF && $1 !~ /^#/ && !seen[$1]++ {print $1}' \
    "$base/packages.x86_64" profile/packages.x86_64 > "$profile/packages.x86_64"
if (( $# )); then
    for package in "${packages[@]}"; do
        grep -Fxq "$package" "$profile/packages.x86_64" || printf '%s\n' "$package" >> "$profile/packages.x86_64"
    done
fi

fs="$profile/airootfs"
cp -a profile/airootfs/. "$fs/"
if (( $# )); then
    # Embed the exact signed local package payload for on-disk installation.
    install_repo="$fs/usr/share/os-of-dreams/install-repo"
    mkdir -p "$install_repo"
    cp repo/x86_64/{ood-*.pkg.tar.zst,ood-*.pkg.tar.zst.sig,public.gpg,fingerprint} "$install_repo/"
    # Official installable desktop/apps, excluding the live/boot tooling.
    awk 'NF && $1 !~ /^#/ {print $1}' profile/packages.x86_64 |
        grep -vxE 'base|linux|linux-firmware|archlinux-keyring|arch-install-scripts|mkinitcpio|archinstall' > "$install_repo/install-packages.txt"
else
    # Never present a broken installation button for unsigned local builds.
    rm -f "$fs/usr/share/applications/ood-install-live.desktop"
fi
# Use the same payload as makepkg until the signed package is published.
for package in "${packages[@]}"; do
    if ! grep -Fxq "$package" "$profile/packages.x86_64"; then
        bash "packages/$package/install.sh" "$fs"
    fi
done
# Seed new accounts independently of the builder's profile and session.
python3 packages/ood-m3/ood-m3-apply --root "$fs" --preset light
# Match the initial Qt color scheme to the new Plasma material without
# overwriting the user's own choices on subsequent logins.
python3 - "$fs/etc/skel/.config/kdeglobals" <<'PY_GLASS'
import configparser, pathlib, runpy, sys
g = runpy.run_path("packages/ood-desktop/ood-glass-assets")
m = runpy.run_path("packages/ood-m3/ood-m3-apply")
p = pathlib.Path(sys.argv[1])
ini = configparser.ConfigParser(interpolation=None)
ini.optionxform = str
ini.read_string(g["colors"](False))
groups = {section: dict(ini[section]) for section in ini.sections()}
groups["General"].pop("Name", None)
p.write_text(m["patch_ini"](p.read_text(), groups))
PY_GLASS
python3 packages/ood-kwin/ood-kwin-apply --root "$fs" --profile balanced --no-reduced-motion
# pacstrap installs ood-windows after copying airootfs. Its environment file
# must not already exist. Give the generated M3/KWin defaults a distinct name.
if grep -Fxq ood-windows "$profile/packages.x86_64"; then
    mv "$fs/etc/environment.d/90-os-of-dreams.conf" "$fs/etc/environment.d/90-ood-defaults.conf"
fi
units="$fs/etc/systemd/system"
# NetworkManager owns network connections, including Wi-Fi.
find "$units" -type l \( -name 'systemd-networkd*' -o -name 'iwd.service' \
    -o -name 'ModemManager.service' -o -name 'sshd.service' \) -delete
mkdir -p "$units/multi-user.target.wants" "$units/graphical.target.wants"
ln -sfn /usr/lib/systemd/system/NetworkManager.service "$units/multi-user.target.wants/"
ln -sfn ../dreamer.service "$units/graphical.target.wants/dreamer.service"
ln -sfn /usr/lib/systemd/system/sddm.service "$units/display-manager.service"
ln -sfn /usr/lib/systemd/system/graphical.target "$units/default.target"

mkarchiso -v -m iso -C "$profile/pacman.conf" -w "$run/work" -o "$run/out" "$profile"
# Verify the actual compressed live filesystem, not just package sources.
# Extract only the small wallpaper directory to avoid another full ISO copy.
unsquashfs -no-progress -d "$run/wallpaper-audit" \
    "$run/work/iso/arch/x86_64/airootfs.sfs" usr/share/wallpapers >/dev/null
python3 - "$root/packages/ood-m3" "$run/wallpaper-audit/usr/share/wallpapers" <<'PY_AUDIT'
import hashlib
from pathlib import Path
import sys
source, installed = map(Path, sys.argv[1:])
expected = {f"Dreams-{i:02}.png" for i in range(1, 8)}
actual = {str(p.relative_to(installed)) for p in installed.rglob("*")
          if p.is_file() or p.is_symlink()}
if actual != expected:
    raise SystemExit(f"Unexpected wallpaper inventory: {actual ^ expected}")
for name in sorted(expected):
    if (installed / name).is_symlink() or hashlib.sha256((installed / name).read_bytes()).digest() != hashlib.sha256((source / name).read_bytes()).digest():
        raise SystemExit(f"Wallpaper digest mismatch: {name}")
print("Wallpaper audit: exactly seven original PNG images, SHA-256 verified")
PY_AUDIT
cd "$run/out"
shopt -s nullglob
images=(os_of_dreams-*.iso)
(( ${#images[@]} == 1 )) || die 'Ожидался один образ OS of Dreams'
iso=${images[0]}
[[ -s $iso ]] || die 'Пустой ISO'
sha256sum "$iso" > "$iso.sha256"
mv -- "$iso" "$iso.sha256" "$root/out/"
printf 'Готово: %s/out/%s\n' "$root" "$iso"
