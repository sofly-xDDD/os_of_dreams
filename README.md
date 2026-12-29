# OS of Dreams · Этапы 1–2

Системный идентификатор проекта — `os_of_dreams`. Live-образ x86_64 наследует
загрузчики, initramfs, права файлов и базовые пакеты из профиля Arch Linux releng.
Брендинг установленной системы и изменение os-release пока не входят в профиль.

## Структура

```text
build.sh                  сборка из корня проекта
profile/
  profiledef.sh           параметры поверх releng
  packages.x86_64         пакеты, объединяемые со списком releng
  pacman.conf             конфигурация pacman для сборки
  airootfs/               файлы внутри live-системы
packages/<имя>/PKGBUILD   будущие рецепты пакетов
repo/x86_64/              пакеты, подписи и индекс os_of_dreams
work/build.*/profile/     готовый профиль archiso
out/                      ISO и SHA-256
```

## Сборка

На Arch Linux x86_64 с доступом к зеркалам и рабочей связкой ключей pacman
из корня проекта на Linux-файловой системе выполните

```bash
sudo pacman -Syu --needed archiso
sudo ./build.sh
(cd out && sha256sum -c ./*.iso.sha256)
```

Официальный ISO можно использовать для загрузки машины сборки.
Скрипт собирает образ из пакетов. Повторные сборки используют системный кэш
`/var/cache/pacman/pkg/`. Каждый запуск оставляет отдельный каталог в `work/`
для диагностики. При повторной сборке за один день файлы в `out/` заменяются.
Для проверки загрузите ISO в виртуальной машине и проверьте вход через SDDM
под dreamer, `echo "$XDG_SESSION_TYPE"` (wayland) и `nmcli device status`.
Профиль наследует консольный доступ root из releng. Используйте его для тестов.

## Этап 2 · Запуск Windows-приложений

В сеансе Plasma откройте доверенный локальный EXE или MSI в Dolphin.
Профиль задаёт обработчик через `/etc/xdg/mimeapps.list`. Пользовательские
ассоциации KDE имеют приоритет. Запускайте приложения от обычного пользователя.
Префиксы разделяют реестр и диск C: разных приложений, но код Wine сохраняет
доступ к пользовательским файлам. Проверяйте происхождение установщиков.

```bash
ood-winrun "$HOME/Downloads/App.exe"
ood-winrun "$HOME/Downloads/Setup.msi"
ood-wininit "$HOME/Downloads/App.exe"  # подготовить и вывести путь без запуска
OOD_WINDOWS_RUNNER=umu-run ood-winrun "$HOME/Downloads/Game.exe"
ood-winrun --fallback-vm "$HOME/Downloads/App.exe"
```

Значения по умолчанию в `/etc/environment.d/90-os-of-dreams.conf`

```ini
OOD_WINDOWS_RUNNER=wine
OOD_PREFIX_ROOT=${HOME}/.local/share/os_of_dreams/prefixes
```

* Раннер задаётся именем или путём к одному исполняемому файлу без аргументов.
  Для Wine используется `wineboot -i`, для umu-run — запуск с пустым аргументом.
  При первом старте umu может понадобиться сеть для скачивания Proton и среды
  выполнения. MSI передаётся в `msiexec /i` через стандартный диск Z: Wine.
* Имя префикса состоит из имени файла и хеша абсолютных путей файла и раннера.
  Перенос установщика или смена раннера создаёт отдельный префикс.
  Запустите установленный EXE из `<префикс>/drive_c/` с исходным раннером,
  чтобы сохранить реестр установщика. Блокировка защищает первую инициализацию.
* Префиксы используют общий кэш шейдеров Mesa в
  `${XDG_CACHE_HOME:-$HOME/.cache}/os_of_dreams/windows/`, если пользователь
  не задал свой `MESA_SHADER_CACHE_DIR`. Лог запусков и ошибок находится в
  `~/.local/state/os_of_dreams/winrun.log`. В live-сеансе без постоянного
  хранилища изменения пропадают после перезагрузки.
* `--fallback-vm` только проверяет наличие команд QEMU, libvirt и WinApps.
  Код 3 означает, что интеграция VM пока недоступна. Файл не запускается.

### Происхождение пакетов

| Источник | Пакеты и назначение |
| --- | --- |
| Arch extra | [wine](https://archlinux.org/packages/extra/x86_64/wine/), winetricks, [vkd3d](https://archlinux.org/packages/extra/x86_64/vkd3d/), Mesa и Vulkan для Intel/AMD |
| Arch multilib | [umu-launcher](https://archlinux.org/packages/multilib/x86_64/umu-launcher/) (команда umu-run), lib32-vkd3d, lib32-mesa, lib32-vulkan-icd-loader, lib32-vulkan-intel, lib32-vulkan-radeon |
| Локальный PKGBUILD | `packages/ood-windows/` содержит команды, desktop-файл и environment.d |
| Опционально вне ISO | [dxvk-bin](https://aur.archlinux.org/packages/dxvk-bin) из AUR для DXVK, [Bottles](https://docs.usebottles.com/getting-started/installation) через Flatpak или отдельный PKGBUILD, [WinApps](https://github.com/winapps-org/winapps) через собственный PKGBUILD и настроенную VM |

Для сборки профиля AUR не требуется. DXVK не устанавливается в обычные
Wine-префиксы автоматически. Для включения внешних пакетов в ISO сначала
проверьте рецепты и соберите подписанные пакеты для `[os_of_dreams]`.

### Сборка и проверка ood-windows

До публикации пакета `build.sh` вызывает тот же `install.sh`, что и PKGBUILD,
и помещает файлы в airootfs. Для сборки отдельного пакета в Arch с base-devel
выполните от обычного пользователя

```bash
(cd packages/ood-windows && makepkg -s)
```

После публикации добавьте `ood-windows` в список пакетов профиля. Тогда
`build.sh` пропустит прямую установку. Системные ассоциации Dolphin остаются
в профиле дистрибутива. Для smoke-теста на macOS или Linux с Python 3.9+
выполните `python3 tests/test_winrun.py -v`. В live-сеансе проверьте
`xdg-mime query default application/x-msi` и
`xdg-mime query default application/vnd.microsoft.portable-executable`.
Ожидаемый обработчик — `ood-winrun.desktop`.

## Локальный репозиторий

Когда появятся подписанные пакеты, разместите их вместе с .sig в repo/x86_64
и добавьте открытый ключ сборщика в доверенные ключи pacman на машине сборки.
Обновляйте индекс после публикации из корня проекта

```bash
(cd repo/x86_64 && repo-add os_of_dreams.db.tar.gz ./*.pkg.tar.zst)
```

В profile/pacman.conf раскомментируйте три строки блока [os_of_dreams],
заменив /srv/os_of_dreams на абсолютный путь к проекту без пробелов.
Сохраните буквальный $arch. Добавьте имена пакетов в profile/packages.x86_64.
Адрес file:// относится только к машине сборки.

## Резерв для следующих этапов

Переменные пока не экспортируются. Будущие значения по умолчанию для сеанса
можно хранить в /etc/environment.d/90-os-of-dreams.conf.

| Этап | Переменные проекта | Будущий каталог пакета |
| --- | --- | --- |
| 3 | OOD_THEME, OOD_COLOR_SCHEME — тема Plasma и палитра M3 Expressive | packages/ood-m3/ |
| 4 | OOD_MOTION_PROFILE, OOD_REDUCED_MOTION — профиль анимаций и ограничение движения | packages/ood-kwin/ |

Имена зарезервированы для будущих компонентов проекта. KWin и Plasma сами эти переменные не читают.
