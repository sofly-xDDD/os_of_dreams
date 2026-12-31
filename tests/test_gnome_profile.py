"""Static profile and shipped asset audit, no current system settings touched."""
import configparser
import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT=Path(__file__).resolve().parents[1]
PACKAGE=ROOT/"packages/ood-gnome"
EXPECTED_WALLPAPERS=[
"58c9e1de2cd78b6f21e29e6dadbf12046f6f3dc098c25450adb2d918ecddcc05",
"df52304f37fbd7f29f1141e34f43dc8ae895228775a5624eeafa0402b8477741",
"7df6623207dcaafcb1bf6b6a0374b23a52d0a045e3bd20a251d5d6223d1a6b1e",
"a749d1b3053fd567a06669ab10805313e18e7a7c966cdfb942a1fdf13397f97e",
"d3b681955d6e6e742f390585d842b42f2b8326cac42ef177bf0e121b1f6a381f",
"91d91cc6b6be2295a9b9a7f70128d39ac431a2a8749b8e93c77711295fe9b3d8",
"b01ea2cb35933f767767df11da6833c95af12a5daa2214279522afacc2ae0971",
]

class GNOME(unittest.TestCase):
    def test_native_profile_only(self):
        packages=set((ROOT/"profile/packages.x86_64").read_text().splitlines())
        self.assertTrue({"gnome-shell","gnome-control-center","gdm","mutter","nautilus","gtk4","libadwaita","wine","archinstall"}<=packages)
        self.assertFalse(any(p.startswith(("kwin","plasma","sddm")) for p in packages if p and not p.startswith("#")))
        self.assertIn("ood-bottles",(ROOT/"build.sh").read_text())
        self.assertIn("Forbidden Plasma package present",(ROOT/"build.sh").read_text())

    def test_enabled_real_effects(self):
        cfg=configparser.ConfigParser(interpolation=None)
        cfg.read(PACKAGE/"dreams-dconf")
        self.assertIn("dash-to-dock@",cfg["org/gnome/shell"]["enabled-extensions"])
        self.assertIn("blur-my-shell@",cfg["org/gnome/shell"]["enabled-extensions"])
        self.assertIn("compiz-alike-magic-lamp-effect@",cfg["org/gnome/shell"]["enabled-extensions"])
        self.assertEqual(cfg["org/gnome/shell/extensions/blur-my-shell/dash-to-dock"]["pipeline"],"'pipeline_liquid_glass'")
        self.assertFalse(cfg["org/gnome/shell/extensions/blur-my-shell/dash-to-dock"].getboolean("static-blur"))
        self.assertEqual(cfg["org/gnome/shell/extensions/ncom/github/hermes83/compiz-alike-magic-lamp-effect"]["effect"],"'sine'")

    def test_wallpaper_exact_bytes(self):
        for i,digest in enumerate(EXPECTED_WALLPAPERS,1):
            self.assertEqual(hashlib.sha256((PACKAGE/f"Dreams-{i:02}.png").read_bytes()).hexdigest(),digest)

    def test_real_icon_theme(self):
        module=runpy.run_path(str(PACKAGE/"dreams-icons.py"))
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            module["generate"](root)
            self.assertIn("Inherits=Adwaita,hicolor",(root/"index.theme").read_text())
            icons=list(root.rglob("*.svg"))
            self.assertGreaterEqual(len(icons),45)
            unique={hashlib.sha256(icon.read_bytes()).hexdigest() for icon in icons}
            self.assertGreaterEqual(len(unique),16)
            for icon in icons: ET.parse(icon)
            for name in ("org.gnome.Nautilus","org.gnome.Settings","com.usebottles.bottles"):
                self.assertTrue(next(root.rglob(name+".svg"),None))

    def test_shell_extension_is_native_esm(self):
        meta=json.loads((PACKAGE/"dreams-shell-metadata.json").read_text())
        self.assertEqual(meta["shell-version"],["51"])
        subprocess.run(["node","--check","--input-type=module"],input=(PACKAGE/"dreams-shell.js").read_text(),text=True,check=True)
        self.assertIn("Shell.AppSystem.get_default()",(PACKAGE/"dreams-shell.js").read_text())

    def test_icon_motion_state_machine(self):
        subprocess.run(["node", str(ROOT/"tests/test_icon_motion.js")], cwd=ROOT, check=True)

    def test_gui_autostart_live_only(self):
        live=ROOT/"profile/airootfs/etc/xdg/autostart/ood-live-installer.desktop"
        self.assertIn("Exec=/usr/bin/ood-install-live --autostart",live.read_text())
        self.assertIn("Terminal=false",live.read_text())
        sudo=ROOT/"profile/airootfs/etc/sudoers.d/10-dreamer-installer"
        self.assertEqual(sudo.read_text().strip(),"dreamer ALL=(root) NOPASSWD: /usr/bin/ood-install-live --backend")

    def test_vm_is_isolated(self):
        script=(ROOT/"ci/gnome-vm-smoke.py").read_text()
        self.assertIn("TemporaryDirectory",script)
        self.assertIn("qcow2",script)
        self.assertIn("OOD-CI-DISK",script)
        self.assertIn("GNOME_GUI_INSTALLER_AUTOSTART_OK",script)
        self.assertIn("DISK_INSTALL_VERIFIED",script)

if __name__=="__main__":
    unittest.main()
