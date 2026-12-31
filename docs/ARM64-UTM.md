# OS of Dreams ARM64 — Apple Silicon / UTM

Отдельный нативный вариант ОС на [Arch Linux ARM](https://archlinuxarm.org/platforms/armv8/generic)
(aarch64). Использует тот же GNOME 51, Liquid Glass (Blur my Shell),
Genie, Dash to Dock, оригинальные SVG, движения иконок и семь оригинальных
обоев, что и x86_64. Сборка на GitHub Actions `ubuntu-24.04-arm`, не
x86-эмуляция; архив базовой ОС проверяется официальным PGP-ключом
Arch Linux ARM, пакеты — обычным pacman.
Без Intel/AMD специфичных драйверов и lib32; Mesa VirtIO + software
fallback, Wayland, SPICE guest agent, ограниченный zram (до 2 ГиБ).
Bottles/Wine для x86 Windows-приложений не включены: ARM64 не делает их
нативно совместимыми; отдельная проверенная x86_64 версия остаётся.

## UTM (Mac M1/M2/M3/M4 и последующие ARM64)

Артефакт — **предустановленный QCOW2**, не Live ISO: пользователь не
форматирует диск вручную и проходит GNOME Initial Setup для своего
имени и пароля. Диск виртуально 32 GiB, на хосте хранится разреженно.
Рекомендуемый путь: UTM → Create New → Virtualize → Linux, QEMU backend
(не Use Apple Virtualization), архитектура ARM64 (aarch64),
4 vCPU, 4–8 GiB RAM по возможностям Mac, UEFI. Не добавлять ISO или
отдельный kernel/initrd. В настройках Drives импортировать скачанный
`.qcow2` как non-removable Disk Image, интерфейс VirtIO, первым в boot
order. Использовать простой VirtIO GPU для первого запуска; VirGL —
опциональный эксперимент после проверки (не гарантируем ускорение Metal).
Не включать emulation x86_64. См. [UTM Drives](https://docs.getutm.app/settings-qemu/drive/drive/)
и [UTM System](https://docs.getutm.app/settings-qemu/system/).

Загрузчик ARM64 EFI fallback `EFI/BOOT/BOOTAA64.EFI` ищет корневой
раздел по UUID, затем GRUB запускает ядро и portable initramfs.
Совместимость Linux 7.4: GRUB передаёт `cgroup_disable=cpuacct` для
обхода падения legacy v1 CPU accounting, выявленного тестом холодной
загрузки. Это не отключает CPU-учёт и ограничения cgroup v2, BPF или
механизмы безопасности. Окончательная проверка — реальный boot-тест.

Система не содержит штатного пользователя alarm, общего пароля,
автологина или SSH-сервера в активном состоянии. В первом мастере
задайте владельца. Сетевой мост не требуется.

## Что проверяет CI

Настоящая native ARM64 сборка, контрольная сумма исходного подписанного
архива, пакетный список, реальные GSettings, сравнение семи PNG,
формат AArch64 ELF и EFI, проверка QCOW2. Затем отдельный ARM runner скачивает именно полученный QCOW2, проверяет SHA-256,
конвертирует его в одноразовую raw-копию; тестовый сервис фиксирует холодную загрузку через UEFI/GRUB
и появление GDM + GNOME Initial Setup; ни один тестовый сервис не
попадает в поставляемый образ. Без nested KVM CI использует медленную TCG-эмуляцию
с четырьмя vCPU и увеличенным временем проверки; macOS/UTM использует HVF. Проверка не эквивалентна запуску
именно UTM на Mac и не проверяет визуальное воспроизведение анимаций.
