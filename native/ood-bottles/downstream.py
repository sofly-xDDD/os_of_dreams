#!/usr/bin/env python3
"""Apply OS of Dreams' small, auditable downstream changes to Bottles 67.13."""
# SPDX-License-Identifier: GPL-3.0-only
from pathlib import Path
import shutil
import sys

root, assets = map(Path, sys.argv[1:3])

def replace(file, old, new, count=1):
    p = root / file
    s = p.read_text()
    if s.count(old) != count:
        raise SystemExit(f"Unexpected upstream context in {file}: {s.count(old)} != {count}")
    p.write_text(s.replace(old, new))

def append(file, asset):
    p = root / file
    p.write_text(p.read_text() + "\n" + (assets / asset).read_text())

replace("meson.build", "APP_NAME = 'Bottles'", "APP_NAME = 'Dreams Bottles'")
replace("bottles/frontend/meson.build", """fs = import('fs')

if not fs.is_file('/' + '.flatpak-info')
  error('file does not exist')
endif
""", "# OS of Dreams maintains a native downstream package; no fabricated Flatpak metadata.\n")
# Keep the original application ID, user data format, and upstream native execution branches.
for file in ("bottles/frontend/bottles.py", "bottles/frontend/cli/cli.py"):
    replace(file, "sys.path.insert(1, pkgdatadir)", 'sys.path.insert(1, pkgdatadir)\nsys.path.insert(2, f"{pkgdatadir}/vendor")')

# The official project does not support host-native packaging. Our derivative is
# explicitly marked as such, never claims to run inside Flatpak or CPAK, and
# leaves per-bottle process isolation/controls intact.
window = root / "bottles/frontend/windows/window.py"
s = window.read_text()
start = s.index("        # Be VERY explicit that non-sandboxed environments are unsupported")
end = s.index("        # Loading view", start)
if "error_dialog.present(self)" not in s[start:end]:
    raise SystemExit("Native guard changed upstream")
s = s[:start] + """        # Native edition: a Wine prefix is not a security sandbox.
        if not os.environ.get("CPAK_CONTAINER_ID") and not Xdp.Portal.running_under_sandbox():
            logging.warning("OS of Dreams native edition: Windows programs may access your user files.")
            def show_native_warning():
                self.show_toast(_("Native edition: run only trusted Windows software."))
                return GLib.SOURCE_REMOVE
            GLib.idle_add(show_native_warning)

""" + s[end:]
window.write_text(s)

replace("bottles/frontend/views/new_bottle_dialog.py", '''        if not self.window or (
            not is_cpak() and not Xdp.Portal.running_under_sandbox()
        ):
            return
''', '''        if not self.window:
            return
''')
for file in ("bottles/frontend/views/list.py", "bottles/frontend/views/bottle_preferences.py"):
    replace(file, '''        if not is_cpak() and not Xdp.Portal.running_under_sandbox():
            return

''', "")

replace("bottles/frontend/main.py", 'about_dialog.set_comments(_("Might not work as expected."))', '''about_dialog.set_application_name("Dreams Bottles")
            about_dialog.set_comments(
                "OS of Dreams native downstream of Bottles. Windows programs can access "
                "your user files unless isolated; install only trusted software. "
                "Bottles upstream does not support this package."
            )''')
replace("bottles/frontend/ui/window.blp", 'title: "Bottles";', 'title: "Dreams Bottles";', 2)
replace("data/com.usebottles.bottles.metainfo.xml.in.in", "<name>Bottles</name>", "<name>Dreams Bottles</name>")
replace("data/com.usebottles.bottles.metainfo.xml.in.in", "<summary>Run Windows software</summary>", "<summary>Run Windows software in OS of Dreams</summary>")
# Original copyright and upstream URLs stay in the app metadata and source archive.
replace("data/com.usebottles.bottles.metainfo.xml.in.in", "<p>Bottles lets you run", "<p>Dreams Bottles is the OS of Dreams native edition. The original Bottles project does not support this native package.</p>\n    <p>Bottles lets you run")
append("bottles/frontend/ui/style.css", "glass.css")
append("bottles/frontend/ui/style-dark.css", "glass-dark.css")
shutil.copyfile(assets / "dreams-bottles.svg", root / "data/icons/hicolor/scalable/apps/com.usebottles.bottles.svg")
