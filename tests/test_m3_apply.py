"""Integration tests in a private airootfs, never the host's /etc or Plasma."""
import configparser
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "packages/ood-m3"
PROGRAM = PACKAGE / "ood-m3-apply"


def ini(path):
    parser = configparser.ConfigParser(interpolation=None)
    parser.optionxform = str
    parser.read_string(path.read_text())
    return parser


def luminance(color):
    channels = [v / 255 for v in bytes.fromhex(color[1:])]
    linear = [v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4 for v in channels]
    return sum(c * w for c, w in zip(linear, (.2126, .7152, .0722)))


class Theme(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "image root"
        self.home = self.root / "etc/skel"
        self.env = self.root / "etc/environment.d/90-os-of-dreams.conf"
        self.config = self.home / ".config"
        for package in ("ood-windows", "ood-m3"):
            subprocess.run(["bash", ROOT / "packages" / package / "install.sh", self.root], check=True)

    def invoke(self, *args, success=True):
        cmd = [sys.executable, self.root / "usr/bin/ood-m3-apply", "--root", self.root, *args]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=15,
                                env={"HOME": str(self.home), "PATH": os.environ["PATH"]})
        if not success:
            self.assertNotEqual(result.returncode, 0)
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def snapshot(self):
        return {p: (p.stat().st_mtime_ns, p.read_bytes() if p.is_file() else None)
                for p in self.root.rglob("*")}

    def check_palette(self, result):
        tokens = result["tokens"]
        self.assertTrue({"primary", "on_primary", "surface", "surface_container", "on_surface",
                         "secondary", "outline", "error"} <= tokens.keys())
        pairs = [("on_primary", "primary")]
        pairs.extend((fg, bg) for fg in ("on_surface", "primary", "secondary", "error", "outline")
                     for bg in ("surface", "surface_container"))
        for fg, bg in pairs:
            a, b = sorted([luminance(tokens[fg]), luminance(tokens[bg])])
            self.assertGreaterEqual((b + .05) / (a + .05), 4.5, (fg, bg))
        return tokens

    def test_presets_and_configs(self):
        for mode in ("light", "dark"):
            with self.subTest(mode=mode):
                t = self.check_palette(self.invoke("--preset", mode))
                self.assertEqual(luminance(t["surface"]) < .5, mode == "dark")
                scheme = ini(self.home / ".local/share/color-schemes/OSOfDreams.colors")
                self.assertEqual(scheme["General"]["ColorScheme"], "OSOfDreams")
                for group in ("Window", "View", "Button", "Selection", "Header", "Complementary", "Tooltip"):
                    for value in scheme["Colors:" + group].values():
                        self.assertRegex(value, r"^\d{1,3},\d{1,3},\d{1,3}$")
                        self.assertTrue(all(int(n) <= 255 for n in value.split(",")))
                self.assertEqual(scheme["Colors:Selection"]["BackgroundNormal"],
                                 ",".join(map(str, bytes.fromhex(t["primary"][1:]))))
                globals_ = ini(self.config / "kdeglobals")
                self.assertEqual(globals_["Colors:Window"], scheme["Colors:Window"])
                for version in (3, 4):
                    folder = self.config / f"gtk-{version}.0"
                    settings = ini(folder / "settings.ini")["Settings"]
                    self.assertEqual(settings["gtk-icon-theme-name"], globals_["Icons"]["Theme"])
                    self.assertEqual(settings["gtk-font-name"], "Roboto 11")
                    css = (folder / "gtk.css").read_text()
                    self.assertEqual(css.count("{"), css.count("}"))
                    self.assertIn("border-radius: 16px;", css)
                    self.assertIn("@define-color ood_primary " + t["primary"] + ";", css)
                    defs = set(re.findall(r"@define-color (\w+) #[0-9a-f]{6};", css))
                    self.assertTrue(set(re.findall(r"@(ood_\w+)", css)) <= defs)
                    self.assertEqual("--accent-bg-color:" in css, version == 4)

    def test_preservation_and_idempotence(self):
        original = self.env.read_text() + "# custom\nKEEP=this\n"
        self.env.write_text(original + "OOD_COLOR_SCHEME=old\nOOD_THEME=other\n")
        folder = self.config / "gtk-3.0"
        folder.mkdir(parents=True)
        (folder / "settings.ini").write_text("[Settings]\ngtk-enable-animations=true\n")
        (folder / "gtk.css").write_text(".custom { padding: 2px; }\n")
        self.invoke("--preset", "dark")
        after = self.snapshot()
        self.invoke("--preset", "dark")
        self.assertEqual(after, self.snapshot())
        self.assertEqual(self.env.read_text(), original + "OOD_THEME=ood-m3\nOOD_COLOR_SCHEME=dark\n")
        self.assertIn("gtk-enable-animations=true", (folder / "settings.ini").read_text())
        self.assertIn(".custom { padding: 2px; }", (folder / "gtk.css").read_text())

    def test_dry_run_and_bad_image(self):
        before = self.snapshot()
        self.check_palette(self.invoke("--dry-run", "--preset", "dark"))
        self.invoke(self.root / "missing.svg", success=False)
        self.assertEqual(before, self.snapshot())

    def test_svg(self):
        svg = self.root / "test.svg"
        svg.write_text('<svg xmlns="http://www.w3.org/2000/svg"><rect fill="#9933ff"/></svg>')
        first = self.check_palette(self.invoke(svg))
        svg.write_text('<svg xmlns="http://www.w3.org/2000/svg"><rect fill="#00ff77"/></svg>')
        second = self.check_palette(self.invoke(svg))
        self.assertNotEqual(first["primary"], second["primary"])

    def test_seven_original_wallpapers(self):
        from PIL import Image
        folder = self.root / "usr/share/wallpapers"
        expected = [f"Dreams-{i:02}.png" for i in range(1, 8)]
        self.assertEqual(sorted(p.name for p in folder.iterdir()), expected)
        for name in expected:
            file = folder / name
            self.assertEqual(file.read_bytes(), (PACKAGE / name).read_bytes())
            with Image.open(file) as image:
                self.assertEqual(image.format, "PNG")
                image.verify()
        self.assertIn("NoExtract = usr/share/wallpapers/* !usr/share/wallpapers/ !usr/share/wallpapers/Dreams-0[1-7].png",
                      (ROOT / "profile/pacman.conf").read_text())
        self.assertIn("Wallpaper audit: exactly seven original PNG images",
                      (ROOT / "build.sh").read_text())

    def test_raster(self):
        try:
            from PIL import Image
        except ImportError:
            self.skipTest("Raster input requires Pillow")
        path = self.root / "cover art.png"
        Image.new("RGB", (192, 108), "#2486ea").save(path)
        self.check_palette(self.invoke(path))

    def test_unprivileged_account(self):
        main = runpy.run_path(str(PROGRAM))["main"]
        original = main.__globals__["environment"]

        def user_only(path, mode):
            if path == Path("/etc/environment.d/90-os-of-dreams.conf"):
                raise PermissionError
            self.assertTrue(path.is_relative_to(self.home))
            original(path, mode)

        with patch.dict(main.__globals__, environment=user_only), \
                patch.dict(os.environ, {"HOME": str(self.home)}, clear=True), \
                patch.object(sys, "argv", ["ood-m3-apply", "--preset", "dark"]), \
                patch("builtins.print"), patch("subprocess.run") as run:
            main()
            run.assert_not_called()
        self.assertIn("OOD_COLOR_SCHEME=dark",
                      (self.config / "environment.d/91-ood-m3.conf").read_text())
        self.assertTrue((self.home / ".local/share/color-schemes/OSOfDreams.colors").is_file())

    def test_first_login_only_once(self):
        main = runpy.run_path(str(PROGRAM))["main"]
        helper = Mock(return_value=True)
        with patch.dict(os.environ, {"HOME": str(self.home)}, clear=True), \
                patch.object(sys, "argv", ["ood-m3-apply", "--first-login"]), \
                patch.dict(main.__globals__, plasma=helper):
            main()
            main()
            helper.assert_called_once_with("plasma-apply-wallpaperimage",
                                           "/usr/share/wallpapers/Dreams-01.png")

    def test_session_guards(self):
        plasma = runpy.run_path(str(PROGRAM))["plasma"]
        with patch.dict(os.environ, {}, clear=True), patch("shutil.which", return_value="/mock"), \
                patch("subprocess.run") as run:
            self.assertFalse(plasma("plasma-apply-colorscheme", "OSOfDreams"))
            run.assert_not_called()
            os.environ["DBUS_SESSION_BUS_ADDRESS"] = "mock"
            with patch("shutil.which", return_value=None):
                self.assertFalse(plasma("plasma-apply-colorscheme", "OSOfDreams"))
                run.assert_not_called()
            run.return_value.stdout = "org.other.desktop"
            self.assertFalse(plasma("plasma-apply-colorscheme", "OSOfDreams"))
            self.assertEqual(run.call_count, 1)
            run.return_value.stdout = " org.kde.plasmashell\n"
            self.assertTrue(plasma("plasma-apply-colorscheme", "OSOfDreams"))
            self.assertEqual(tuple(run.call_args.args[0]), ("plasma-apply-colorscheme", "OSOfDreams"))


if __name__ == "__main__":
    unittest.main()
