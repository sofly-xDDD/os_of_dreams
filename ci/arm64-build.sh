#!/usr/bin/env bash
# Build ONLY on an ephemeral native aarch64 GitHub Actions runner.
# All partition operations target a newly created regular file via its loop device.
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true && "${RUNNER_ENVIRONMENT:-}" == github-hosted && $EUID == 0 && $(uname -m) == aarch64 ]]
source_dir="$(realpath "$(dirname "$0")/..")"
out="$(realpath -m "${1:?output directory}")"
[[ "$out" == "$source_dir"/out-arm64 ]]
mkdir -p "$out"
work="$(mktemp -d "${RUNNER_TEMP:?}/dreams-arm64.XXXXXX")"
disk="$work/disk.raw"
root="$work/root"
mkdir "$root" "$work/gnupg"
chmod 700 "$work/gnupg"
loop=''
cleanup() {
  set +e
  if mountpoint -q "$root"; then umount -R "$root"; fi
  if [[ -n "$loop" && "$(losetup -n -O BACK-FILE "$loop")" == "$disk" ]]; then losetup -d "$loop"; fi
  # The temp directory is owned by this invocation and never points outside runner temp.
  if [[ "$work" == "${RUNNER_TEMP}/dreams-arm64."* ]] && ! mountpoint -q "$root"; then rm -rf -- "$work"; fi
}
trap cleanup EXIT
# Project-published build key fingerprint (archlinuxarm.org/about/package-signing).
fingerprint=68B3537F39A313B3E574D06777193F152BDBE6A6
curl --fail --location --retry 3 --proto '=https' --proto-redir '=https'   "https://keyserver.ubuntu.com/pks/lookup?op=get&search=0x$fingerprint" -o "$work/signing.asc"
gpg --homedir "$work/gnupg" --batch --import "$work/signing.asc"
gpg --homedir "$work/gnupg" --batch --with-colons --fingerprint "$fingerprint" | grep -F "fpr:::::::::$fingerprint:"
archive=ArchLinuxARM-aarch64-latest.tar.gz
verified=0
for mirror in https://ca.us.mirror.archlinuxarm.org/os https://mirror.math.princeton.edu/pub/archlinuxarm/os https://de3.mirror.archlinuxarm.org/os; do
  if curl --fail --location --retry 2 --connect-timeout 20 --max-time 900 --proto '=https' --proto-redir '=https' "$mirror/$archive" -o "$work/$archive" &&
     curl --fail --location --retry 2 --connect-timeout 20 --max-time 60 --proto '=https' --proto-redir '=https' "$mirror/$archive.sig" -o "$work/$archive.sig" &&
     gpg --homedir "$work/gnupg" --batch --status-fd 1 --verify "$work/$archive.sig" "$work/$archive" >"$work/signature.txt" &&
     grep -E "^\\[GNUPG:\\] VALIDSIG .*($fingerprint)( |$)" "$work/signature.txt"; then
     verified=1; printf 'Bootstrap mirror: %s\n' "$mirror" | tee "$out/bootstrap.txt"; break
  fi
done
[[ "$verified" == 1 ]] || { echo 'No trusted signed Arch Linux ARM rootfs could be retrieved'; exit 1; }
sha256sum "$work/$archive" | sed "s#${work}/##" >> "$out/bootstrap.txt"
cat "$work/signature.txt" >> "$out/bootstrap.txt"
# Sparse 32 GiB GPT disk: EFI partition and root partition. Never format a host disk.
truncate -s 32G "$disk"
sfdisk "$disk" <<'GPT'
label: gpt
unit: sectors

start=2048, size=1048576, type=U, name="Dreams EFI"
start=1050624, type=L, name="Dreams Root"
GPT
loop="$(losetup --find --show --partscan "$disk")"
[[ "$loop" =~ ^/dev/loop[0-9]+$ && "$(losetup -n -O BACK-FILE "$loop")" == "$disk" ]]
udevadm settle || true
for attempt in {1..20}; do [[ -b "${loop}p1" && -b "${loop}p2" ]] && break; sleep 1; done
[[ -b "${loop}p1" && -b "${loop}p2" ]]
mkfs.vfat -F 32 -n DREAMSEFI "${loop}p1"
mkfs.ext4 -F -L DREAMSROOT -m 0 "${loop}p2"
mount "${loop}p2" "$root"
bsdtar -xpf "$work/$archive" -C "$root"
rm -f -- "$work/$archive" "$work/$archive.sig"
mkdir -p "$root/efi" "$root/dev/pts" "$root/proc" "$root/sys" "$root/run"
mount "${loop}p1" "$root/efi"
# Chroot sees only minimum virtual character devices, not runner block devices.
mount -t tmpfs -o mode=0755,nosuid tmpfs "$root/dev"
mkdir -p "$root/dev/pts" "$root/dev/shm"
for node in 'null 1 3' 'zero 1 5' 'random 1 8' 'urandom 1 9' 'tty 5 0'; do
  read -r name major minor <<< "$node"; mknod -m 666 "$root/dev/$name" c "$major" "$minor"
done
ln -s /proc/self/fd "$root/dev/fd"
ln -s /proc/self/fd/0 "$root/dev/stdin"; ln -s /proc/self/fd/1 "$root/dev/stdout"; ln -s /proc/self/fd/2 "$root/dev/stderr"
mount -t devpts -o newinstance,ptmxmode=0666,mode=0620 devpts "$root/dev/pts"
ln -s pts/ptmx "$root/dev/ptmx"
mount -t tmpfs -o nosuid,nodev tmpfs "$root/dev/shm"
mount -t proc proc "$root/proc"
mount -t sysfs -o ro,nosuid,nodev,noexec sysfs "$root/sys"
mount -t tmpfs -o nosuid,nodev tmpfs "$root/run"
rm -f "$root/etc/resolv.conf"
cp -L /etc/resolv.conf "$root/etc/resolv.conf"
root_uuid="$(blkid -s UUID -o value "${loop}p2")"
efi_uuid="$(blkid -s UUID -o value "${loop}p1")"
printf 'UUID=%s / ext4 defaults,noatime 0 1\nUUID=%s /efi vfat umask=0077 0 2\n' "$root_uuid" "$efi_uuid" > "$root/etc/fstab"
install -d "$root/build-ood"
cp -a "$source_dir/packages/ood-gnome" "$source_dir/native/ood-gnome-extensions" "$root/build-ood/"
cp "$source_dir/ci/validate_gsettings.py" "$source_dir/profile/arm64/packages.txt" "$root/build-ood/"
# All package signatures required; repository metadata follows the upstream ALARM policy.
cat > "$root/etc/pacman.d/mirrorlist" <<'MIRRORS'
Server = https://ca.us.mirror.archlinuxarm.org/$arch/$repo
Server = https://de3.mirror.archlinuxarm.org/$arch/$repo
Server = https://mi.us.mirror.archlinuxarm.org/$arch/$repo
MIRRORS
cat > "$root/build-ood/configure.sh" <<'GUEST'
#!/usr/bin/env bash
set -euo pipefail
[[ $(uname -m) == aarch64 && -d /build-ood && -d /efi ]]
# The rootfs has a preinstalled signed Arch Linux ARM keyring.
pacman-key --init
pacman-key --populate archlinuxarm
# Enforce upstream package-signature policy even on an older bootstrap.
sed -i -E 's/^[[:space:]]*#?[[:space:]]*SigLevel[[:space:]]*=.*/SigLevel = Required DatabaseOptional/' /etc/pacman.conf
grep -Eq '^SigLevel[[:space:]]*=[[:space:]]*Required DatabaseOptional' /etc/pacman.conf
mapfile -t packages < <(grep -vE '^(#|$)' /build-ood/packages.txt)
pacman -Syu --noconfirm --needed "${packages[@]}" base-devel
gnome-shell --version 2>/dev/null | grep -E '51[.]'
# Package checks use the same validated, architecture-independent assets as x86.
useradd -m -U oodbuilder
chown -R oodbuilder:oodbuilder /build-ood
for p in ood-gnome ood-gnome-extensions; do
  cd "/build-ood/$p"
  runuser -u oodbuilder -- makepkg --verifysource --noconfirm
  runuser -u oodbuilder -- makepkg --nodeps --check --noconfirm --nosign
done
pacman -U --noconfirm /build-ood/ood-gnome/*.pkg.tar.* /build-ood/ood-gnome-extensions/*.pkg.tar.*
# Remove unavailable x86-only Bottles favorite; do not pretend x86 Windows runs natively.
sed -i "s/,'com.usebottles.bottles.desktop'//" /etc/dconf/db/local.d/10-dreams-gnome
python /build-ood/validate_gsettings.py /etc/dconf/db/local.d/10-dreams-gnome /usr/share/gnome-shell/extensions
dconf update
# Reserve a bounded compressed RAM swap device, no fixed disk swap.
cat > /etc/systemd/zram-generator.conf <<'ZRAM'
[zram0]
zram-size = min(ram / 2, 2048)
compression-algorithm = zstd
swap-priority = 100
ZRAM
printf '%s\n' 'LANG=en_US.UTF-8' > /etc/locale.conf
sed -i 's/^#en_US.UTF-8 UTF-8/en_US.UTF-8 UTF-8/' /etc/locale.gen
locale-gen
ln -sf /usr/share/zoneinfo/UTC /etc/localtime
printf 'os-of-dreams\n' > /etc/hostname
# Use portable initramfs (runner hardware autodetection would omit guest drivers).
sed -i -E '/^HOOKS=/s/\bautodetect\b[[:space:]]*//' /etc/mkinitcpio.conf
mkinitcpio -P
# Native AArch64 fallback bootloader reads kernel/initramfs from root ext4.
# GRUB rather than a hardcoded host NVRAM entry: works with fresh UEFI variables.
[[ -e /boot/Image || -e /boot/Image.gz ]]
if [[ ! -e /boot/Image ]]; then gzip -dc /boot/Image.gz > /boot/Image; fi
# Use the installed kernel preset's default image.
initrd="$(find /boot -maxdepth 1 -type f -name 'initramfs*.img' ! -name '*fallback*' -printf '%f\n' | sort | head -1)"
[[ -n "$initrd" && -s "/boot/$initrd" ]]
mkdir -p /boot/grub /efi/EFI/BOOT
cat > /boot/grub/grub.cfg <<GRUB
set timeout=3
set default=0
menuentry 'OS of Dreams AArch64' {
    search --no-floppy --fs-uuid --set=root $ROOT_UUID
    # Linux 7.4 cpuacct_account_field() can follow a NULL legacy CSS.
    # Disable only the legacy v1 cpuacct controller; cgroup v2 CPU statistics and
    # CPU resource controls are separate and remain enabled.
    linux /boot/Image root=UUID=$ROOT_UUID rw rootwait cgroup_disable=cpuacct console=tty0 console=ttyAMA0,115200n8
    initrd /boot/$initrd
}
GRUB
cat >/build-ood/embedded-grub.cfg <<GRUB
search --no-floppy --fs-uuid --set=root $ROOT_UUID
set prefix=(\$root)/boot/grub
configfile /boot/grub/grub.cfg
GRUB
grub-mkstandalone -O arm64-efi --modules='part_gpt ext2 normal linux configfile search search_fs_uuid fat' -o /efi/EFI/BOOT/BOOTAA64.EFI "boot/grub/grub.cfg=/build-ood/embedded-grub.cfg"
test -s /efi/EFI/BOOT/BOOTAA64.EFI
# New owner creates credentials on first boot; no shared default passwords.
getent passwd alarm >/dev/null && userdel -r alarm || true
userdel -r oodbuilder
passwd -l root
install -d -m 0750 /etc/sudoers.d
printf '%%wheel ALL=(ALL:ALL) ALL\n' > /etc/sudoers.d/10-dreams-wheel
chmod 0440 /etc/sudoers.d/10-dreams-wheel
visudo -c
cat > /etc/gdm/custom.conf <<'GDM'
[daemon]
InitialSetupEnable=True
GDM
systemctl --root=/ disable sshd.service systemd-networkd.service systemd-networkd-wait-online.service haveged.service 2>/dev/null || true
systemctl --root=/ enable gdm.service NetworkManager.service systemd-resolved.service systemd-timesyncd.service
systemctl --root=/ set-default graphical.target
# Identity and secret material generated uniquely on first boot.
rm -f /etc/ssh/ssh_host_* /var/lib/systemd/random-seed /var/lib/dbus/machine-id
: > /etc/machine-id
ln -s /etc/machine-id /var/lib/dbus/machine-id
ln -sf /run/systemd/resolve/stub-resolv.conf /etc/resolv.conf
mkdir -p /etc/os-of-dreams
printf 'arch=aarch64\nvariant=utm\n' > /etc/os-of-dreams/installed-profile
# keep explicit OS packages; uninstall temporary build toolchain and caches
pacman -Rns --noconfirm base-devel
pacman -Scc --noconfirm
# pacman chooses "no" for removing every cached package in noninteractive mode.
# This directory is inside the freshly built guest; keep no installation archives.
find /var/cache/pacman/pkg -maxdepth 1 -type f -delete
# Regenerate the local (non-distributed) pacman trustroot per VM.
gpgconf --homedir /etc/pacman.d/gnupg --kill all || true
rm -rf /etc/pacman.d/gnupg
install -d -m 0700 /etc/pacman.d/gnupg
cat > /etc/systemd/system/ood-arm-keyring.service <<'UNIT'
[Unit]
Description=Initialize per-VM Arch Linux ARM package trust
ConditionPathExists=!/var/lib/ood-arm-keyring.ready
Before=graphical.target
[Service]
Type=oneshot
ExecStart=/usr/bin/pacman-key --init
ExecStart=/usr/bin/pacman-key --populate archlinuxarm
ExecStartPost=/usr/bin/touch /var/lib/ood-arm-keyring.ready
RemainAfterExit=yes
[Install]
WantedBy=multi-user.target
UNIT
systemctl --root=/ enable ood-arm-keyring.service
GUEST
chmod 755 "$root/build-ood/configure.sh"
chroot "$root" /usr/bin/env ROOT_UUID="$root_uuid" /bin/bash /build-ood/configure.sh
chroot "$root" pacman -Q > "$out/arm64-packages.txt"
# Audit exact package architecture, no x86-only drivers or live accounts.
chroot "$root" pacman -Q ood-gnome ood-gnome-extensions
! grep -Eq '^(plasma[^ ]*|kwin[^ ]*|sddm|lib32-[^ ]*|ood-bottles|wine) ' "$out/arm64-packages.txt"
! grep -Eq '^(alarm|oodbuilder|dreamer):' "$root/etc/passwd"
test "$(awk -F: '$1=="root"{print substr($2,1,1)}' "$root/etc/shadow")" = '!'
file "$root/usr/bin/gnome-shell" "$root/efi/EFI/BOOT/BOOTAA64.EFI" | tee "$out/arm64-architecture.txt"
grep -Ei 'ARM aarch64|ARM64|Aarch64' "$out/arm64-architecture.txt"
for image in "$source_dir"/packages/ood-gnome/Dreams-*.png; do
  cmp "$image" "$root/usr/share/wallpapers/$(basename "$image")"
done
test "$(find "$root/usr/share/wallpapers" -maxdepth 1 -name 'Dreams-*.png' | wc -l)" = 7
echo 'ARM wallpaper audit: all seven originals preserved.'
rm -rf "$root/build-ood"
sync
# Punch holes for freed package archives in the sparse loop-backed raw image.
fstrim -v "$root" || echo "Loop filesystem TRIM unavailable; continuing with compression."
umount -R "$root"
losetup -d "$loop"; loop=''
# Convert before test; the distributable stays unmodified. QEMU boots a separate overlay.
name="os_of_dreams-$(date -u +%Y.%m.%d)-aarch64-utm.qcow2"
qemu-img convert -p -O qcow2 -c "$disk" "$out/$name"
qemu-img check "$out/$name"
qemu-img info "$out/$name" > "$out/arm64-image.txt"
(cd "$out"; sha256sum "$name" > "$name.sha256"; sha256sum -c "$name.sha256")
printf '%s %s\n' "${GITHUB_SHA:-unknown}" "${GITHUB_REF:-unknown}" > "$out/provenance.txt"
loop="$(losetup --find --show --partscan "$disk")"
[[ "$loop" =~ ^/dev/loop[0-9]+$ && "$(losetup -n -O BACK-FILE "$loop")" == "$disk" ]]
udevadm settle || true
for attempt in {1..20}; do [[ -b "${loop}p2" ]] && break; sleep 1; done
mount "${loop}p2" "$root"
mkdir -p "$root/usr/local/bin"
cat > "$root/usr/local/bin/ood-arm-ci-probe" <<'PROBE'
#!/usr/bin/env bash
set -eu
exec >/dev/ttyAMA0 2>&1
for i in $(seq 1 300); do
  if [[ $(uname -m) == aarch64 ]] &&
      systemctl is-active --quiet gdm.service &&
      pgrep -x gnome-shell >/dev/null &&
      pgrep -f '[/]gnome-initial-setup( |$)' >/dev/null &&
      test -s /efi/EFI/BOOT/BOOTAA64.EFI &&
      test -s /etc/os-of-dreams/installed-profile; then
    echo ARM64_GDM_INITIAL_SETUP_OK; exit 0
  fi
  sleep 2
done
journalctl -b -u gdm --no-pager -n 50
echo ARM64_GDM_INITIAL_SETUP_FAILED
exit 1
PROBE
chmod 755 "$root/usr/local/bin/ood-arm-ci-probe"
cat > "$root/etc/systemd/system/ood-arm-ci-probe.service" <<'UNIT'
[Unit]
Description=Test-only native ARM boot probe
After=gdm.service local-fs.target
[Service]
Type=oneshot
TimeoutStartSec=660
ExecStart=/usr/local/bin/ood-arm-ci-probe
[Install]
WantedBy=graphical.target
UNIT
systemctl --root="$root" enable ood-arm-ci-probe.service
umount "$root"
losetup -d "$loop"; loop=''
python3 "$source_dir/ci/arm64-vm-smoke.py" "$disk" "$out/arm64-vm.log"
(cd "$out"; sha256sum -c "$name.sha256")
chown -R "${SUDO_UID:?}:${SUDO_GID:?}" "$out"
