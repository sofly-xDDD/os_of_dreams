#!/usr/bin/env bash
set -euo pipefail

die() { printf 'Ошибка: %s\n' "$*" >&2; exit 1; }
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
root="$(pwd -P)"
[[ $(uname -s) == Linux && $(uname -m) == x86_64 ]] || die 'Нужен Arch Linux x86_64'
(( EUID == 0 )) || die 'Запустите sudo ./build.sh'
for tool in mkarchiso pacman-conf sha256sum python3; do
    command -v "$tool" >/dev/null || die "Не найден $tool"
done

packages=(ood-windows ood-m3 ood-kwin ood-installer ood-snapshots ood-desktop)
[[ $# == 0 || ( $# == 1 && $1 == --local-repo ) ]] || die 'Использование: ./build.sh [--local-repo]'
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
# Use the same payload as makepkg until the signed package is published.
for package in "${packages[@]}"; do
    if ! grep -Fxq "$package" "$profile/packages.x86_64"; then
        bash "packages/$package/install.sh" "$fs"
    fi
done
# Seed new accounts independently of the builder's profile and session.
python3 packages/ood-m3/ood-m3-apply --root "$fs" --preset light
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
cd "$run/out"
shopt -s nullglob
images=(os_of_dreams-*.iso)
(( ${#images[@]} == 1 )) || die 'Ожидался один образ OS of Dreams'
iso=${images[0]}
[[ -s $iso ]] || die 'Пустой ISO'
sha256sum "$iso" > "$iso.sha256"
mv -- "$iso" "$iso.sha256" "$root/out/"
printf 'Готово: %s/out/%s\n' "$root" "$iso"
