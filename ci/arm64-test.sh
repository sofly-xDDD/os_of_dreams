#!/usr/bin/env bash
# Test an exact, previously built QCOW2 via a disposable raw copy.
set -euo pipefail
[[ "${GITHUB_ACTIONS:-}" == true && "${RUNNER_ENVIRONMENT:-}" == github-hosted && $EUID == 0 && $(uname -m) == aarch64 ]]
source_dir="$(realpath "$(dirname "$0")/..")"
out="$(realpath "${1:?output directory}")"
[[ "$out" == "$source_dir"/out-arm64 ]]
shopt -s nullglob
images=("$out"/os_of_dreams-*-aarch64-utm.qcow2)
[[ ${#images[@]} == 1 && -f "${images[0]}" && ! -L "${images[0]}" ]]
image="${images[0]}"
(cd "$out"; sha256sum -c "./$(basename "$image").sha256")
qemu-img check "$image"
# A backing image would be an undeclared dependency and is forbidden.
qemu-img info --output=json "$image" | python3 -c 'import json,sys; d=json.load(sys.stdin); assert d["format"]=="qcow2" and not d.get("backing-filename")'
work="$(mktemp -d "${RUNNER_TEMP:?}/dreams-arm64.XXXXXX")"
disk="$work/disk.raw"
root="$work/root"
mkdir "$root"
loop=''
cleanup() {
  set +e
  if mountpoint -q "$root"; then umount "$root"; fi
  if [[ -n "$loop" && "$(losetup -n -O BACK-FILE "$loop")" == "$disk" ]]; then losetup -d "$loop"; fi
  if [[ "$work" == "${RUNNER_TEMP}/dreams-arm64."* ]] && ! mountpoint -q "$root"; then rm -rf -- "$work"; fi
  chown -R "${SUDO_UID:?}:${SUDO_GID:?}" "$out"
}
trap cleanup EXIT
qemu-img convert -f qcow2 -O raw -S 4096 "$image" "$disk"
loop="$(losetup --find --show --partscan "$disk")"
[[ "$loop" =~ ^/dev/loop[0-9]+$ && "$(losetup -n -O BACK-FILE "$loop")" == "$disk" ]]
udevadm settle || true
for attempt in {1..20}; do [[ -b "${loop}p2" ]] && break; sleep 1; done
[[ -b "${loop}p2" ]]
mount "${loop}p2" "$root"
mkdir -p "$root/usr/local/bin"
# The probe is only installed AFTER copying from the distributable; no production test user or hook.
cat > "$root/usr/local/bin/ood-arm-ci-probe" <<'PROBE'
#!/usr/bin/env bash
set -eu
exec >/dev/ttyAMA0 2>&1
echo ARM64_PROBE_STARTED
getent passwd gnome-initial-setup || true
for i in $(seq 1 540); do
  if [[ $(uname -m) == aarch64 ]] &&
      systemctl is-active --quiet gdm.service &&
      pgrep -x gnome-shell >/dev/null &&
      pgrep -f '(^|/)gnome-initial-setup([[:space:]]|$)' >/dev/null &&
      test -s /efi/EFI/BOOT/BOOTAA64.EFI &&
      test -s /etc/os-of-dreams/installed-profile; then
    echo ARM64_GDM_INITIAL_SETUP_OK; exit 0
  fi
  if (( i == 1 || i % 15 == 0 )); then
    echo "ARM64_PROBE_WAIT $(date -Is) iteration=$i"
    systemctl is-active gdm.service || true
    ps -eo user,comm,args | grep -E '[g]nome-shell|[g]nome-initial-setup|[g]dm|[a]ccounts-daemon' | head -30 || true
    loginctl list-sessions --no-pager || true
    journalctl -b -u gdm --no-pager -n 20 || true
    journalctl -b _COMM=gnome-shell --no-pager -n 10 || true
  fi
  sleep 2
done
journalctl -b -u gdm --no-pager -n 80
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
TimeoutStartSec=1200
ExecStart=/usr/local/bin/ood-arm-ci-probe
[Install]
WantedBy=graphical.target
UNIT
systemctl --root="$root" enable ood-arm-ci-probe.service
umount "$root"
losetup -d "$loop"; loop=''
python3 "$source_dir/ci/arm64-vm-smoke.py" "$disk" "$out/arm64-vm.log"
(cd "$out"; sha256sum -c "./$(basename "$image").sha256")
