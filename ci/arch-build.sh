#!/usr/bin/env bash
# Run only in a fresh, disposable Arch container. See docs/RELEASE.md.
set -euo pipefail
[[ -f /.dockerenv && -f /etc/arch-release && $(uname -m) == x86_64 && $EUID == 0 ]]
[[ -d /source && -d /export && ! -e /build ]]
mkdir /build
cd /build
cp -R /source/{build.sh,packages,native,profile} .
mkdir -p repo/x86_64
pacman-key --init
pacman-key --populate archlinux
pacman -Syu --noconfirm --needed archlinux-keyring archiso base-devel python python-pillow desktop-file-utils libisoburn archinstall kwin extra-cmake-modules cmake ninja qt6-tools vulkan-headers gettext kcmutils kguiaddons ki18n kdecoration

# Smoke-test local plugin import using the same installed Arch API as the ISO.
python - <<'PY_PLUGIN'
from pathlib import Path
from archinstall.lib.plugins import load_plugin, plugins
load_plugin(Path("/build/packages/ood-installer/ood_archinstall.py"))
assert any(k.startswith("ood_archinstall") and hasattr(p, "on_install") for k, p in plugins.items()), "Dreams installer plugin not loaded"
PY_PLUGIN
visudo -cf profile/airootfs/etc/sudoers.d/10-dreamer-installer

# These packages contain interpreted sources. All check() dependencies are
# installed above. pacstrap resolves the full runtime dependency graph below.
useradd -m -U builder
chown -R builder:builder packages native
for dir in packages/ood-*; do
    (
        cd "$dir"
        runuser -u builder -- makepkg --verifysource --noconfirm
        runuser -u builder -- makepkg --nodeps --check --noconfirm --nosign
    )
    cp "$dir"/*.pkg.tar.zst repo/x86_64/
done

# Build the pinned native shader effect against exactly the KWin in the ISO.
(
    cd native/ood-refraction
    runuser -u builder -- makepkg --verifysource --noconfirm
    runuser -u builder -- makepkg --nodeps --check --noconfirm --nosign
    cp ./*.pkg.tar.zst /build/repo/x86_64/
)
# A restored Actions cache can contain local packages signed by an earlier
# ephemeral CI key, even with cache exclusions. Remove only generated OOD
# packages and detached signatures before pacstrap; keep upstream Arch cache.
find /var/cache/pacman/pkg -maxdepth 1 -type f -name 'ood-*.pkg.tar.*' -delete

# Ephemeral trust is scoped to this container. Never export its secret key.
(
    cd repo/x86_64
    export GNUPGHOME
    GNUPGHOME=$(mktemp -d)
    gpg --batch --pinentry-mode loopback --passphrase '' --quick-generate-key \
        'OS of Dreams CI <build@os-of-dreams.invalid>' ed25519 sign 0
    key=$(gpg --batch --with-colons --list-secret-keys | awk -F: '$1=="fpr" && !seen++ {print $10}')
    [[ -n $key ]]
    gpg --batch --export "$key" > "$GNUPGHOME/public.gpg"
    cp "$GNUPGHOME/public.gpg" public.gpg
    printf "%s\n" "$key" > fingerprint
    pacman-key --add "$GNUPGHOME/public.gpg"
    pacman-key --lsign-key "$key"
    for package in ./*.pkg.tar.zst; do
        gpg --batch --local-user "$key" --detach-sign "$package"
        pacman-key --verify "$package.sig" "$package"
    done
    repo-add --sign --key "$key" --include-sigs os_of_dreams.db.tar.gz ./*.pkg.tar.zst
    pacman-key --verify os_of_dreams.db.sig os_of_dreams.db
)

./build.sh --local-repo
(cd out && sha256sum -c ./*.iso.sha256)
images=(out/os_of_dreams-*.iso)
[[ ${#images[@]} == 1 ]]
xorriso -osirrox on -indev "${images[0]}" -extract /arch/pkglist.x86_64.txt out/pkglist.x86_64.txt
for dir in packages/ood-*; do
    awk -v name="${dir##*/}" '$1 == name {print; found=1} END {exit !found}' out/pkglist.x86_64.txt
done
awk '$1 == "ood-refraction" {print; found=1} END {exit !found}' out/pkglist.x86_64.txt
pacman -Q archiso pacman kwin > out/builder.txt
cp out/*.iso out/*.iso.sha256 out/pkglist.x86_64.txt out/builder.txt /export/
