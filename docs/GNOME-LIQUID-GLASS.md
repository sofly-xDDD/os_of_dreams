# Dreams GNOME · техническая архитектура и проверка

## Визуальная модель

Референс — публичные материалы Apple WWDC25:
[Meet Liquid Glass](https://developer.apple.com/videos/play/wwdc2025/219/),
[Get to know the new design system](https://developer.apple.com/videos/play/wwdc2025/356/),
[Build an AppKit app](https://developer.apple.com/videos/play/wwdc2025/310/),
[Build a SwiftUI app](https://developer.apple.com/videos/play/wwdc2025/323/),
[Build a UIKit app](https://developer.apple.com/videos/play/wwdc2025/284/).
Разобраны описания демонстраций: оптический слой отдельно от текста,
концентрические радиусы и постепенное изменение формы, свет и глубина,
анимация от нажатого элемента, видимая реакция наведения, контраст текста,
светлые/тёмные материалы, системные ограничения reduced motion.
Не утверждаем идентичность закрытым алгоритмам Apple или покадровое
совпадение всех анимаций.

GNOME 51, Mutter, GDM (без Plasma). Используем закреплённые версии
расширений с рецензиями GNOME 51:
[Blur my Shell 81](https://extensions.gnome.org/extension/3193/blur-my-shell/)
(живой backdrop/pipeline рефракции), [Dash to Dock 111](https://extensions.gnome.org/extension/307/dash-to-dock/),
[Magic Lamp 25](https://extensions.gnome.org/extension/3740/compiz-alike-magic-lamp-effect/)
(Genie, собственный патч повторной активации). Архивы SHA-256,
соответствующие GPL исходники включены в пакеты. Не выполняем скрипты
установки с внешних сайтов. Dconf задаёт явные значения по умолчанию;
настройки пользователя имеют приоритет. Собственное расширение
Dreams добавляет приложение в меню, перенос часов и мягкий hover Dock.

GTK CSS изменяет вид реальных приложений Nautilus и GNOME Control Center,
сохраняет поиск, файлы, системные настройки, доступность. Глобальное
меню приложений macOS, полная пиксельная идентичность Finder и
System Settings и каждая проприетарная анимация не реализованы.
Оригинальный набор Dreams (46+ имён SVG), наследование Adwaita: объёмный
мягкий глянец, компактные силуэты, лёгкий объём и цветные символы в духе
раннего TouchWiz (2010–2012), без использования ресурсов Samsung.

## Дисковый установщик

GTK4/libadwaita запускается автоматически только в LiveCD через XDG
Autostart. Пользователь подтверждает точный путь целевого диска.
Backend повторно проверяет типа/размера/идентичность, исключает
смонтированные или занятые диски и требует подписанные локальные
архивы. Только этот точный backend разрешён live sudoers. Пароль
хешируется до передачи backend, в логах не должен появляться.
Archinstall 4.5 управляет разметкой, базовой установкой, GRUB и
учётной записью; локальный модуль переносит GNOME, настройки,
Bottles и OOD-пакеты с обязательной проверкой подписей. После
установки проверяются fstab, ядро/initramfs, GRUB, логин и GDM.
Live-автологин и разрешения не передаются.

## Приёмка

1. Успешная сборка ISO; package list должен исключать Plasma/KWin/SDDM,
   присутствуют GNOME/Mutter и все шесть OOD-пакетов; семь исходных PNG
   сверяются SHA-256.
2. Проверка GSettings по реальным схемам 51, отсутствие невалидных данных;
   штатный GNOME Shell и GUI installer должны запуститься в QEMU.
3. Реальная установка в одноразовый qcow2 (без дисков хоста), GDM и
   установленные приложения, подтверждённые fstab/GRUB/профиль.
4. Ручной визуальный QA: Dock, топбар, Finder-like Nautilus, системные
   настройки, Genie туда/обратно, уведомления, окна, lock screen,
   hardware renderer и VM fallback. Измерить 60 FPS отдельно.
5. Если GPU-эффекты несовместимы, `ood-gnome --safe` из Console или
   recovery TTY, затем перезапуск GNOME; reduced motion сохраняет доступность.
6. Запустить Dreams Bottles, реальный Wine-префикс, повторное открытие и
   сохранение данных. Native Bottles не является Flatpak и не имеет
   контейнерной изоляции Flatpak по умолчанию. Не запускайте неизвестные EXE.
