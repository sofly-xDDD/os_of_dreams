# Dreams Bottles
OS of Dreams' source derivative of [Bottles](https://github.com/bottlesdevs/Bottles), version 67.13 (commit `0cece97fa0ee5f4343f6c06ab451b9e3a09daa66`). GPL-3.0-only; original contributors, attribution and notices preserved. This is **unofficial** and maintained independently by OS of Dreams, not endorsed by upstream.

This package builds the real GTK4/libadwaita GUI and CLI, not a mockup or custom runner. It preserves Bottles' prefix formats, application ID, runner/component management, dependency installer, backup/restore and program launching. The OS of Dreams visual layer is app-local and supports the existing light and dark schemes. Specular gradients, raised glass surfaces, focus treatments and an original icon are implemented; true behind-window optical refraction requires the OS compositor and is not something GTK CSS alone provides.

Native distribution is not an upstream-supported environment. Windows executables can read or modify user files with ordinary user permissions. Wine prefixes are not security sandboxes. Only install software you trust. Upstream optional per-bottle process isolation controls are left in place but not verified on this downstream system. The first run may require network access to download a supported Wine runner or components. UMU/Proton integration is optional (Arch multilib `umu-launcher`), and WineBridge and gaming component availability depend on current upstream component support.

## Build
On current x86_64 Arch Linux, in this directory (as a normal user with base-devel and sudo configured):
```sh
makepkg -s --noconfirm
sudo pacman -U ood-bottles-*.pkg.tar.zst
```
The pinned source and vendor dependencies are checksum verified by makepkg. Versioning support (FVS2) builds offline from the same commit and Go vendor set specified by upstream. The pure Python wheels are private to the application, not installed into the system Python package collection. Python package source archives accompany these wheels. Corresponding sources, local changes and PKGBUILD are included under `/usr/share/doc/ood-bottles/source`. Launch from the app grid (Dreams Bottles), `bottles`, or use `bottles-cli --help`.

## Verification checklist
- Build on Arch, run Meson checks, verify `fvs2 --help`.
- Install package and inspect `/usr/bin/bottles`, `/usr/bin/bottles-cli`, the GNOME desktop file, schemas and compiled GResources.
- Launch Bottles from GNOME, open About and verify Dreams Bottles branding and the native package warning.
- Switch light/dark, open library, new bottle dialog, bottle details, preferences; confirm readability and keyboard focus.
- With Internet access, install a runner and create a test bottle; run a known harmless local Windows binary and exercise backup/restore. Do not equate packaging success with this end-to-end check.
