# Release checklist — Dreams GNOME

- Work in experimental branch feat/gnome-liquid-glass; do not merge to dev/main without approval.
- Verify CI checks, actual GSettings, exact archives, native Bottles compile, signed packages.
- CI exports ISO, SHA-256, package manifest and provenance. ISO artifacts expire after 3 days.
- Verify absence of KDE Plasma/KWin/SDDM in actual package manifest.
- Run separate QEMU VM disposable disk workflow; check GUI autostart and installer backend log.
- Manually boot real ISO with UEFI and BIOS VM and test all user workflows before stable release.
- Never run installation automation against a physical disk. The only automated target is an explicitly created, isolated QEMU qcow2.
