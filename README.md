# OS of Dreams · Этапы 1–7

## Dreams Glass · экспериментальная ветка

Настоящий Arch Linux x86_64 с Plasma Desktop/KWin Wayland, а не веб-симуляция.
Режим Dreams Glass по умолчанию, Dreams Desktop (Android) сохранён в SDDM,
как и стандартный Plasma. Liquid Glass здесь — оригинальные SVG-материалы,
нативное размытие/compositing KWin; оптическое преломление реализовано нативным GLSL-эффектом с физической
моделью линзы. Точный аналог Windows Snap Assist пока не реализован.

См. [Dreams Glass: компоненты, установка и приёмка](docs/LIQUID-GLASS.md).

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
packages/<имя>/PKGBUILD   рецепты пакетов
repo/x86_64/              пакеты, подписи и индекс os_of_dreams
work/build.*/profile/     готовый профиль archiso
out/                      ISO и SHA-256
```

## Сборка

На Arch Linux x86_64 с доступом к зеркалам и рабочей связкой ключей pacman
из корня проекта на Linux-файловой системе выполните

```bash
sudo pacman -Syu --needed archiso python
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

При сборке через `--local-repo` пакет устанавливается через pacman. Тогда
`build.sh` пропустит прямую установку. Системные ассоциации Dolphin остаются
в профиле дистрибутива. Для smoke-теста на macOS или Linux с Python 3.9+
выполните `python3 tests/test_winrun.py -v`. В live-сеансе проверьте
`xdg-mime query default application/x-msi` и
`xdg-mime query default application/vnd.microsoft.portable-executable`.
Ожидаемый обработчик — `ood-winrun.desktop`.

## Локальный репозиторий

По умолчанию `build.sh` устанавливает файлы пакетов через их `install.sh`.
Для проверки установки через pacman поместите все шесть подписанных пакетов
и их подписи в чистый `repo/x86_64/`. На сборочной машине pacman должен
доверять проверенному ключу сборщика. В каталоге проекта без пробелов выполните

```bash
(cd repo/x86_64 && repo-add --sign --include-sigs os_of_dreams.db.tar.gz ./*.pkg.tar.zst)
sudo ./build.sh --local-repo
```

Этот режим добавляет [os_of_dreams] и имена пакетов только во временную
копию профиля. Оставьте блок в исходном pacman.conf закомментированным.
Подписи пакетов и базы обязательны. Адрес file:// относится к машине сборки.
При пакетной установке настройки M3 и KWin помещаются в
`90-ood-defaults.conf`, а `90-os-of-dreams.conf` устанавливает ood-windows.

## Этап 3 · Тема OS of Dreams

Встроенная коллекция: семь фотографий `Dreams-01.png` – `Dreams-07.png` в оригинальном разрешении.

Базовый пресет — светлый. Plasma использует Breeze, шрифт Roboto и иконки
Papirus. Для GTK 3 используется adw-gtk3, для GTK 4 — Adwaita. В GTK кнопки
и поля имеют радиус 16 px, карточки и всплывающие панели — 24 px.
При первом входе Plasma устанавливает обои Dreams-01. После успешной установки
метка в `~/.local/state/os_of_dreams/` защищает последующий выбор пользователя.
В новом ISO штатные изображения KDE исключены через NoExtract в профиле
сборки; проверка сжатой файловой системы подтверждает ровно семь PNG и их
SHA-256. Пользовательские файлы не удаляются, возможность добавить свои
обои остаётся.

```bash
ood-m3-apply --preset light
ood-m3-apply --preset dark --dry-run
ood-m3-apply --preset dark
OOD_COLOR_SCHEME=dark ood-m3-apply "$HOME/Pictures/sky.jpg"
```

Путь к изображению выбирает источник палитры и не меняет обои. Для растровых
изображений нужен Pillow. Для SVG до 8 МиБ читаются явные атрибуты цветов
`#RRGGBB` без загрузки внешних ресурсов. Автономный генератор использует
оттенок по HLS и подбирает светлоту под роли Material 3. Он проверяет
11 пар перед записью по порогу [WCAG AA](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html)
4,5:1 для обычного текста. JSON содержит токены и коэффициенты контраста.
`--dry-run` только печатает результат.

* `~/.local/share/color-schemes/OSOfDreams.colors` и `~/.config/kdeglobals`
  задают роли KDE. В активном сеансе с D-Bus утилита проверяет через
  `qdbus6` наличие plasmashell перед запуском помощников Plasma.
  Без сеанса изменения доступны при следующем входе.
* В `~/.config/gtk-{3,4}.0/` обновляются ключи `settings.ini` и блок
  OOD в `gtk.css`. Для уже открытых приложений может потребоваться перезапуск.
* При сборке `build.sh` вызывает `ood-m3-apply --root "$fs" --preset light`.
  Результат попадает в `/etc/skel`, а `OOD_THEME=ood-m3` и
  `OOD_COLOR_SCHEME=light` добавляются в `/etc/environment.d/90-os-of-dreams.conf`
  с сохранением переменных Windows. Пакеты не владеют одним файлом одновременно.
* При отсутствии прав записи в системный каталог используется
  `~/.config/environment.d/91-ood-m3.conf`. Для изменения только системных
  переменных выполните `sudo ood-m3-apply --system --preset dark`.
  Переменные environment.d применяются в новых сеансах. Пользовательский
  файл с номером 91 имеет приоритет над системным файлом с номером 90.

[Matugen](https://archlinux.org/packages/extra/x86_64/matugen/) включён
в live-образ как дополнительная утилита. Генератор ood-m3 работает и без него.
[kde-material-you-colors](https://aur.archlinux.org/packages/kde-material-you-colors)
отложен как опциональный пакет AUR. Сборка пакета и запуск всех тестов

```bash
(cd packages/ood-m3 && makepkg -s)
python3 -B -m unittest discover -s tests -v
```

Для полной проверки растровых изображений установите Pillow в среде тестов.
При сборке через `--local-repo` скрипт `build.sh`
пропустит прямую установку из исходников и сохранит генерацию настроек для новых пользователей.

## Этап 4 · Профили движения KWin 6

KWin задаёт скорость анимаций, выбор эффектов и разрешение разрывов кадра
в [kwinrc](https://github.com/KDE/kwin/blob/Plasma/6.6/src/kwin.kcfg).
[Размытие](https://github.com/KDE/kwin/blob/master/src/plugins/blur/blur.kcfg)
видно на поверхностях, которые его запрашивают. Настройки теней в
[breezerc](https://github.com/KDE/breeze/blob/master/kdecoration/breezesettingsdata.kcfg)
действуют на декорации Breeze. Приложения с собственными декорациями могут
рисовать свои тени.

Обычный KWin-скрипт может управлять расположением окон. Для переходов
масштаба и прозрачности здесь используется [скриптовый эффект](https://github.com/KDE/kwin/blob/master/src/scripting/scriptedeffect.cpp).
Кривая [OutBack](https://doc.qt.io/qt-6/qeasingcurve.html) даёт небольшой
выход за конечный размер. Жёсткость и затухание пружин встроенного
[Slide](https://github.com/KDE/kwin/blob/master/src/plugins/slide/slide.cpp)
рассчитываются внутри KWin. Физика перетаскивания и движение с учётом
скорости отпускания окна в этом пакете не реализованы. Профили отключают
разрывы кадра через AllowTearing=false. Они не меняют частоту дисплея,
VRR, драйверы и режимы DRM/KMS.

### Выбор профиля

| Профиль | Эффект открытия | Масштаб при открытии | Открытие / закрытие | BlurStrength | Тень Breeze |
| --- | --- | --- | --- | --- | --- |
| expressive | Dreams Motion | 94% | 270 / 160 мс | 11 | большая |
| balanced | Scale | 95% | 180 / 180 мс | 8 | средняя |
| snappy | Scale | 98% | 120 / 120 мс | 5 | малая |
| reduced | отключён | 100% | без перехода | выключено | малая |

Указаны расчётные длительности с учётом AnimationDurationFactor KWin.
Реальное время показа зависит от планирования кадров. По умолчанию в
образе выбран balanced. Профили управляют также выбором эффектов
сворачивания, разворачивания и смены рабочих столов. В reduced отключаются
управляемые эффекты и множитель времени KWin установлен в 0. Приложения
и сторонние эффекты могут воспроизводить собственные анимации.

```bash
ood-kwin-apply --profile expressive --dry-run
ood-kwin-apply --profile expressive
OOD_MOTION_PROFILE=snappy ood-kwin-apply
OOD_REDUCED_MOTION=1 ood-kwin-apply --profile expressive
ood-kwin-apply --profile balanced --no-reduced-motion
```

`--profile` имеет приоритет над `OOD_MOTION_PROFILE`. При включённом
`OOD_REDUCED_MOTION` сохраняется выбранный профиль, а применяется reduced.
Параметры `--reduced-motion` и `--no-reduced-motion` переопределяют этот флаг.
Явно выбранный профиль reduced всегда ограничивает движение. В режиме
`--dry-run` выводится JSON без записи файлов и вызовов D-Bus.

Команда обновляет `~/.config/kwinrc` и `~/.config/breezerc`. Переменные
добавляются к `/etc/environment.d/90-os-of-dreams.conf`. Без прав записи
используется `~/.config/environment.d/92-ood-kwin.conf`. Новый процесс
сеанса получит эти переменные после повторного входа. Для переключения
из уже открытого терминала задайте профиль явно.

### Установка и проверка

`build.sh` устанавливает утилиту и пакет KWin/Effect в
`/usr/share/kwin/effects/oodmotion/`, затем подготавливает `/etc/skel`
через `--root` без D-Bus. В режиме `--local-repo`
пакет ood-kwin устанавливает pacman.
Отдельный пакет можно собрать от обычного пользователя с base-devel в Arch.

```bash
(cd packages/ood-kwin && makepkg -s)
python3 -B -m unittest discover -s tests -v
```

Для полной проверки нужны Pillow и Node.js в тестовой среде. В самой
Plasma JavaScript исполняет KWin. При применении утилита проверяет
Wayland, шину сеанса и процесс владельца org.kde.KWin. Для действующего
kwin_wayland запрашивается перечитывание настроек и переключение эффектов.
Без сеанса файлы сохраняются до следующего входа. В live-сеансе проверьте
эффекты после переключения профиля

```bash
ood-kwin-apply --profile expressive --no-reduced-motion
qdbus6 org.kde.KWin /Effects org.kde.kwin.Effects.loadedEffects
```

Для expressive в списке ожидается oodmotion, для balanced и snappy — scale.
В reduced оба должны отсутствовать. Проверьте запуск и быстрое закрытие
Konsole, диалогов и полноэкранных окон. Измерять пропуски кадров следует
на целевой видеокарте и дисплее.

## Этап 5 · План установки и первый вход

### План установки

`ood-install` сохраняет план в `/etc/os-of-dreams/install-manifest.json` текущей
системы. Для предварительного расчёта без диска и без прав root используйте

```bash
ood-install --target /dev/nvme0n1p2 --size-gib 64 --username alex \
  --layout ru --timezone Europe/Moscow --filesystem btrfs --dry-run
```

`--dry-run` выводит JSON без записи. `--plan-only` (по умолчанию) записывает
манифест. Для сохранения в другом каталоге добавьте
`--manifest-dir "$HOME/installation"`. Скопируйте нужный план с live-системы
перед перезагрузкой. Пароли в манифест не входят.

* С `--size-gib` ёмкость моделируется. Без него Linux проверяет цель через
  [lsblk](https://man.archlinux.org/man/lsblk.8.en). Смонтированные устройства,
  активные зависимые тома и устройства только для чтения отклоняются.
* Для расчёта приняты 24 ГиБ под систему, запас 4 ГиБ для Btrfs или 2 ГиБ
  для ext4 и ещё 1 ГиБ под EFI при выборе целого диска. Для отдельного
  раздела предполагается отдельный ESP. Это оценка для новой установки.
  headroom_bytes показывает разницу между ёмкостью и бюджетом. Существующие
  данные и свободное место внутри текущей ФС при этом не учитываются.
* Явный `--execute` открывает [интерактивный archinstall](https://archlinux.org/packages/extra/any/archinstall/).
  Требуются x86_64 Arch live с точкой монтирования /run/archiso/bootmnt,
  root, TTY, реальное блочное устройство и повторный ввод пути. После
  подтверждения план проверяется заново. Моделирование ёмкости запрещено.

**Ограничение бэкенда.** Манифест служит для сверки. ood-install-live открывает archinstall
без автоответов и может выбрать другой диск. Вручную проверьте целевой диск,
разметку, пользователя, раскладку и часовой пояс до подтверждения записи.
Установка может уничтожить данные. Самостоятельная установка Arch (без модуля Dreams Glass) не переносит
пакеты OS of Dreams, настройки /etc/skel или манифест из live-образа.

### Мастер первого входа

В профиле OS of Dreams мастер из `/etc/skel/.config/autostart/ood-oobe.desktop`
запускается в пользовательском сеансе Plasma Wayland. Он предлагает GPU,
Wine или UMU, каталог префиксов, светлую или тёмную тему с необязательными
обоями и один из четырёх профилей движения. Для просмотра параметров выполните

```bash
ood-oobe --dry-run --gpu intel-mesa --runner umu-run \
  --prefix-root "$HOME/Games/Prefixes" --theme dark --motion expressive
```

Для применения без диалогов в Plasma замените `--dry-run` на `--apply`.
Выбор GPU (auto, amd-mesa, intel-mesa, nvidia-open) сохраняется как
предпочтение. Мастер не устанавливает пакеты драйверов и не меняет ядро.
Переменные GPU и Windows записываются в
`~/.config/environment.d/93-ood-oobe.conf` и вступают в силу при следующем
входе. Палитру и движение применяют ood-m3-apply и ood-kwin-apply.

Без сеанса мастер ничего не изменяет. Отмена или ошибка оставляет возможность
повторного запуска командой `ood-oobe`. Метка
`~/.local/state/os_of_dreams/oobe.done` появляется только после успеха.
Для сборки пакета в Arch выполните `(cd packages/ood-installer && makepkg -s)`.
Профиль live содержит все шесть пакетов проекта через их install.sh.

## Этап 6 · Снимки и выпуск

`ood-snapshot` работает с профилем Snapper `root` для корня Btrfs.
На live-образе с overlay, на ext4 или без настроенного профиля операции
пропускаются со статусом `skipped`. Включение, проверка пары pre/post,
план восстановления, проверка ISO в виртуальной машине и выпуск
описаны в [релизном чеклисте](docs/RELEASE.md).

```bash
./ci/check.sh
ood-snapshot --dry-run create
ood-snapshot --dry-run rollback-plan 42
```

[GitHub Actions](.github/workflows/ci.yml) проверяет исходники и тесты.
На доверенных ветках и тегах отдельное задание собирает пакеты и ISO в Arch
Linux x86_64. Успешная сборка сама по себе не подтверждает загрузку ISO.

## Этап 7 · Dreams Desktop (резервная Android-оболочка)

Дистрибутив по-прежнему Arch Linux x86_64, а не Android/AOSP. В live-образе
резервный сеанс SDDM — **Dreams Desktop** (`ood-desktop.desktop`).
В качестве основного интерфейса запускается [Plasma Mobile](https://plasma-mobile.org/about/)
на KWin Wayland вместо Plasma Desktop. Обычный Plasma Desktop остаётся
в списке сеансов SDDM для диагностики и восстановления.

Пакет `ood-desktop` хранит настройки первого запуска:

* Docked Mode включён: обычные приложения открываются в перемещаемых и
  изменяемых окнах, а не принудительно на весь экран. Можно переключить
  полноэкранный режим и переключать приложения.
* Folio — системный экран запуска с поиском, списком приложений, избранным,
  страницами и виджетами. Работают штатная шторка уведомлений, статус-бар,
  жестовая панель и карточки приложений Plasma Mobile.
* Шторка настроена на четыре колонки: Wi-Fi, Bluetooth, не беспокоить,
  тёмный режим, звук и другие реальные системные быстрые действия. Кнопки
  смартфонной связи и фонарика отключены по умолчанию. Настройки открывает
  Plasma Settings; на ПК используются стандартные сервисы Linux.
* Шрифт Roboto, палитра и обои Dreams-01 наследуются из ood-m3. Движение
  управляется существующей утилитой ood-kwin-apply, за исключением параметров,
  которые сам Plasma Mobile блокирует для корректной работы оболочки.

Сеанс заполняет `$XDG_CONFIG_HOME/plasmamobilerc` (или
`~/.config/plasmamobilerc`) только если файла ещё нет; существующий профиль
не перезаписывается. Настройки, изменённые пользователем, сохраняются.
Мастер Plasma Mobile не дублирует уже предусмотренный OS of Dreams OOBE
в новых профилях. Для возврата к обычному рабочему столу выйдите из сеанса
и выберите Plasma в SDDM.

Сборка: как в предыдущих этапах, `sudo ./build.sh` либо `sudo ./build.sh --local-repo`.
Проверки исходников: `./ci/check.sh`. Перед слиянием требуется
[ручная проверка сеанса по чеклисту](docs/ANDROID-DESKTOP.md).

Это базовый этап миграции логики интерфейса. Он ещё не является полной
реализацией Pixel/Android Desktop: собственный постоянный dock, Material 3
Expressive-компоненты самой оболочки, системные жесты «Назад» для
произвольных Linux-приложений, новые декорации окон и экран блокировки
подлежат дальнейшей разработке. Запуск APK здесь не реализован.
