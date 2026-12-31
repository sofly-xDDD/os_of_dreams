"""Local archinstall installer hook. Installs the ISO's signed OOD packages on the selected target."""
from pathlib import Path
import os
import re
import shutil
import stat
import subprocess
import tempfile

__archinstall__version__ = 4.5
REPO = Path("/usr/share/os-of-dreams/install-repo")
OOD = ("ood-gnome", "ood-gnome-extensions", "ood-installer", "ood-snapshots", "ood-windows")
OPTIONAL = ("ood-bottles",)


def run(*args, **kwargs):
    return subprocess.run([str(x) for x in args], check=True, **kwargs)


def target_guard(target):
    if target != Path("/mnt/archinstall") or target.is_symlink() or target.resolve() != target:
        raise RuntimeError("Unexpected archinstall target: " + str(target))
    fs = run("findmnt", "-n", "-o", "SOURCE,FSTYPE", "--mountpoint", target,
             capture_output=True, text=True).stdout.split()
    if len(fs) != 2 or not fs[0].startswith("/dev/") or fs[1] not in ("ext4", "btrfs", "xfs", "f2fs"):
        raise RuntimeError("Installation target is not a mounted disk filesystem")
    if not (target / "etc/arch-release").is_file() or not (target / "usr/bin/pacman").is_file():
        raise RuntimeError("Install the base system first")


def archives(repo=REPO):
    result = []
    for package in (*OOD, *OPTIONAL):
        candidates = sorted(repo.glob(f"{package}-[0-9]*.pkg.tar.zst"))
        if package in OPTIONAL and not candidates:
            continue
        if len(candidates) != 1 or not Path(str(candidates[0]) + ".sig").is_file():
            raise RuntimeError("Missing or ambiguous signed package: " + package)
        if candidates[0].is_symlink() or Path(str(candidates[0]) + ".sig").is_symlink():
            raise RuntimeError("Unexpected symlink in installer bundle")
        result.append(candidates[0])
    return result


def copy_defaults(source, target):
    # No live accounts, sudoers, device configuration or user home is copied.
    # Preserve pre-existing skeleton files and never follow a symbolic link.
    for src in sorted(source.rglob("*")):
        dest = target / src.relative_to(source)
        if src.is_symlink() or any(p.is_symlink() for p in (dest, *dest.parents)):
            raise RuntimeError("Unexpected symlink in profile defaults")
        if src.is_dir():
            dest.mkdir(parents=True, exist_ok=True)
        elif src.is_file() and not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)
            dest.chmod(stat.S_IMODE(src.stat().st_mode))


def install(target, repo=REPO):
    target_guard(target)
    pkgs, fingerprint = validate_bundle(repo)
    temp = Path(tempfile.mkdtemp(prefix="ood-install-", dir=target / "var/tmp"))
    inside = "/" + str(temp.relative_to(target))
    trusted = False
    def chroot(*cmd):
        return run("/usr/bin/arch-chroot", target, *cmd)
    try:
        # Official repository packages are installed first. No disabled signatures
        # and no unsigned payloads. A temporary, locally trusted CI public key
        # verifies only the explicitly listed OOD package archives.
        for pkg in pkgs:
            shutil.copyfile(pkg, temp / pkg.name)
            sig = Path(str(pkg) + ".sig")
            shutil.copyfile(sig, temp / sig.name)
        shutil.copyfile(repo / "public.gpg", temp / "public.gpg")
        chroot("/usr/bin/pacman-key", "--add", inside + "/public.gpg")
        trusted = True
        chroot("/usr/bin/pacman-key", "--lsign-key", fingerprint)
        # Enforce signature policy even if a custom archinstall config changed it.
        conf = temp / "pacman.conf"
        original = (target / "etc/pacman.conf").read_text()
        original = re.sub(r"(?m)^\s*LocalFileSigLevel\s*=.*$", "", original)
        conf.write_text(original.replace("[options]", "[options]\nLocalFileSigLevel = Required", 1))
        chroot("/usr/bin/pacman", "-U", "--config", inside + "/pacman.conf", "--noconfirm",
               *(inside + "/" + pkg.name for pkg in pkgs))
        chroot("/usr/bin/dconf", "update")
        run("systemctl", "--root", target, "enable", "gdm.service", "NetworkManager.service")
        run("systemctl", "--root", target, "set-default", "graphical.target")
        (target / "etc/os-of-dreams").mkdir(exist_ok=True)
        (target / "etc/os-of-dreams/installed-profile").write_text("Dreams GNOME\n")
    finally:
        try:
            if trusted:
                chroot("/usr/bin/pacman-key", "--delete", fingerprint)
        finally:
            shutil.rmtree(temp)


def validate_bundle(repo=REPO):
    pkgs = archives(repo)
    for name in ("public.gpg", "fingerprint", "install-packages.txt"):
        path = repo / name
        if not path.is_file() or path.is_symlink():
            raise RuntimeError("Missing or invalid install bundle: " + name)
    fingerprint = (repo / "fingerprint").read_text().strip()
    if not re.fullmatch(r"[A-F0-9]{40,64}", fingerprint):
        raise RuntimeError("Malformed build key fingerprint")
    # Verify the exact bundled public key before trusting it in the target keyring.
    result = run("gpg", "--batch", "--with-colons", "--show-keys", repo / "public.gpg",
                 text=True, capture_output=True).stdout
    primary = [line.split(":")[9] for line in result.splitlines() if line.startswith("fpr:")]
    if primary != [fingerprint]:
        raise RuntimeError("Bundle key does not match the fingerprint")
    for pkg in pkgs:
        # gpgv verifies the detached signature against only the bundled key.
        run("gpgv", "--keyring", repo / "public.gpg", str(pkg) + ".sig", pkg)
    packages = repo.joinpath("install-packages.txt").read_text().splitlines()
    if not packages or any(not re.fullmatch(r"[a-z0-9@._+-]+", name) for name in packages):
        raise RuntimeError("Invalid application package manifest")
    return pkgs, fingerprint


class Plugin:
    def on_install(self, installation):
        target = Path(installation.target)
        target_guard(target)
        if os.geteuid() != 0:
            raise RuntimeError("root required")
        # Use the Arch installer's package transaction and selected mirrors.
        packages = REPO.joinpath("install-packages.txt").read_text().splitlines()
        if not packages or any(not re.fullmatch(r"[a-z0-9@._+-]+", name) for name in packages):
            raise RuntimeError("Invalid application package manifest")
        installation.pacman.strap(packages)
        install(target)
