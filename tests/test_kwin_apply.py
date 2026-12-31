"""KWin smoke tests with a private root, a simulated bus and no running Plasma."""
import configparser
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "packages/ood-kwin"
SKEL = Path("etc/skel/.config")
API = runpy.run_path(str(PACKAGE / "ood-kwin-apply"))
SESSION = {"XDG_SESSION_TYPE": "wayland", "WAYLAND_DISPLAY": "wayland-0",
           "DBUS_SESSION_BUS_ADDRESS": "mock"}


def parse(path):
    ini = configparser.ConfigParser(interpolation=None)
    ini.optionxform = str
    ini.read_string(path.read_text())
    return ini


class Motion(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "image root"
        self.config = self.root / SKEL
        self.env = self.root / API["ENV_FILE"]
        self.effect = self.root / "usr/share/kwin/effects/oodmotion"
        subprocess.run(["bash", PACKAGE / "install.sh", self.root], check=True)

    def invoke(self, *args, success=True, **env):
        cmd = [sys.executable, self.root / "usr/bin/ood-kwin-apply", "--root", self.root, *args]
        result = subprocess.run(cmd, check=False, text=True, capture_output=True, timeout=15,
                                env={"PATH": os.environ["PATH"], "HOME": str(self.root), **env})
        if not success:
            self.assertNotEqual(result.returncode, 0)
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_profiles(self):
        for name, effect, duration in (("expressive", "oodmotion", 270), ("balanced", "scale", 180),
                                       ("snappy", "scale", 120), ("reduced", None, 0)):
            with self.subTest(name=name):
                plan = self.invoke(OOD_MOTION_PROFILE=name)
                self.assertEqual(plan["effective_profile"], name)
                kwin = parse(self.config / "kwinrc")
                self.assertFalse(kwin.getboolean("Compositing", "AllowTearing"))
                active = [key for key in ("oodmotion", "scale", "fade", "glide")
                          if kwin.getboolean("Plugins", key + "Enabled")]
                self.assertEqual(active, [effect] if effect else [])
                self.assertEqual(kwin.getboolean("Plugins", "blurEnabled"), bool(effect))
                factor = kwin.getfloat("KDE", "AnimationDurationFactor")
                section = "Effect-" + (effect or "scale")
                self.assertAlmostEqual(kwin.getint(section, "Duration") * factor, duration)
                self.assertTrue(0 < kwin.getfloat(section, "InScale") <= 1)
                self.assertTrue(1 <= kwin.getint("Effect-blur", "BlurStrength") <= 15)
                shadow = parse(self.config / "breezerc")["Common"]
                self.assertIn(shadow["ShadowSize"], ["ShadowSmall", "ShadowMedium", "ShadowLarge"])
                self.assertTrue(25 <= int(shadow["ShadowStrength"]) <= 255)

    def test_default_matches_skeleton(self):
        self.invoke()
        for filename in ("kwinrc", "breezerc"):
            actual = parse(self.config / filename)
            skeleton = parse(ROOT / "profile/airootfs" / SKEL / filename)
            for section in actual.sections():
                self.assertEqual(dict(actual[section]), dict(skeleton[section]))

    def test_reduced_override(self):
        result = self.invoke("--profile", "expressive", OOD_REDUCED_MOTION="true")
        self.assertEqual(result["effective_profile"], "reduced")
        self.assertFalse(any(result["kwinrc"]["Plugins"].values()))
        self.assertIn("OOD_MOTION_PROFILE=expressive", self.env.read_text())
        self.assertIn("OOD_REDUCED_MOTION=1", self.env.read_text())
        restored = self.invoke("--no-reduced-motion", OOD_MOTION_PROFILE="expressive",
                               OOD_REDUCED_MOTION="1")
        self.assertTrue(restored["kwinrc"]["Plugins"]["oodmotionEnabled"])
        self.assertIn("OOD_REDUCED_MOTION=0", self.env.read_text())

    def test_previous_stages_and_existing_kconfig(self):
        subprocess.run(["bash", ROOT / "packages/ood-windows/install.sh", self.root], check=True)
        subprocess.run([sys.executable, ROOT / "packages/ood-m3/ood-m3-apply", "--root",
                        self.root, "--preset", "dark"], check=True, stdout=subprocess.DEVNULL)
        old = self.env.read_text()
        self.assertIn("OOD_WINDOWS_RUNNER=wine", old)
        self.assertIn("OOD_PREFIX_ROOT=${HOME}", old)
        self.assertIn("OOD_THEME=ood-m3", old)
        self.assertIn("OOD_COLOR_SCHEME=dark", old)
        globals_before = (self.config / "kdeglobals").read_bytes()
        kwin = self.config / "kwinrc"
        kwin.write_text("# local\n[Plugins]\ncustomEnabled=true\nscaleEnabled=false\n"
                        "[Script-test][Options]\ncustomKey=12\n")
        self.invoke("--profile", "balanced")
        before = (kwin.read_bytes(), self.env.read_bytes())
        self.invoke("--profile", "balanced")
        self.assertEqual(before, (kwin.read_bytes(), self.env.read_bytes()))
        self.assertEqual(old + "OOD_MOTION_PROFILE=balanced\nOOD_REDUCED_MOTION=0\n",
                         self.env.read_text())
        self.assertEqual((self.config / "kdeglobals").read_bytes(), globals_before)
        self.assertIn("# local", kwin.read_text())
        self.assertEqual(parse(kwin)["Script-test][Options"]["customKey"], "12")
        self.assertTrue(parse(kwin).getboolean("Plugins", "customEnabled"))

    def test_dry_run_and_invalid_input(self):
        plan = self.invoke("--dry-run", "--profile", "snappy", **SESSION)
        self.assertEqual(plan["session"], "dry-run")
        self.invoke(OOD_MOTION_PROFILE="invalid", success=False)
        self.invoke(OOD_REDUCED_MOTION="invalid", success=False)
        self.invoke("--profile", "unknown", success=False)
        self.assertFalse(self.config.exists())
        self.assertFalse(self.env.exists())
        self.assertTrue((self.root / "etc/xdg/autostart/ood-refraction.desktop").is_file())

    def test_user_fallback(self):
        plan = API["settings"]("snappy", False)
        save = API["save"]
        def deny_system(path, groups):
            if path == self.env:
                raise PermissionError
            API["update"](path, groups)
        with patch.dict(save.__globals__, update=deny_system):
            save(plan, self.config, self.env, offline=False)
        self.assertFalse(self.env.exists())
        self.assertIn("OOD_MOTION_PROFILE=snappy", (self.config / API["USER_FILE"]).read_text())
        self.assertTrue((self.config / "kwinrc").is_file())

    def test_no_session_no_dbus(self):
        with patch.dict(os.environ, {}, clear=True), patch("subprocess.run") as run:
            self.assertEqual(API["refresh"]({}), "offline")
            os.environ.update(SESSION)
            with patch("shutil.which", return_value=None):
                self.assertEqual(API["refresh"]({}), "offline")
            with patch("shutil.which", return_value="qdbus6"):
                os.environ["XDG_SESSION_TYPE"] = "x11"
                self.assertEqual(API["refresh"]({}), "offline")
            run.assert_not_called()

    def test_only_wayland_owner_may_reload(self):
        replies = {"NameHasOwner": "false", "GetConnectionUnixProcessID": "234",
                   "loadedEffects": "scale\nblur\nother", "loadEffect": "true"}
        calls = []

        def qdbus(args, **kwargs):
            calls.append(args)
            reply = replies.get(args[3].split(".")[-1], "")
            return subprocess.CompletedProcess(args, 0, reply)

        with patch.dict(os.environ, SESSION, clear=True), patch("shutil.which", return_value="qdbus6"), \
                patch("subprocess.run", side_effect=qdbus), patch("time.sleep"), \
                patch.object(Path, "read_text", return_value="kwin_x11") as owner:
            self.assertEqual(API["refresh"]({}), "offline")
            owner.assert_not_called()
            replies["NameHasOwner"] = "true"
            self.assertEqual(API["refresh"]({}), "offline")
            self.assertFalse(any(cmd[1] == "org.kde.KWin" for cmd in calls))
            owner.return_value = "kwin_wayland\n"
            plugins = API["settings"]("expressive", False)["kwinrc"]["Plugins"]
            self.assertEqual(API["refresh"](plugins), "requested")
            self.assertIn(["qdbus6", "org.kde.KWin", "/KWin", "org.kde.KWin.reconfigure"], calls)
            self.assertIn(["org.kde.kwin.Effects.unloadEffect", "scale"], [cmd[-2:] for cmd in calls])
            self.assertIn(["org.kde.kwin.Effects.loadEffect", "oodmotion"], [cmd[-2:] for cmd in calls])
            self.assertFalse(any("other" in cmd for cmd in calls))

    def test_effect_metadata(self):
        meta = json.loads((self.effect / "metadata.json").read_text())
        self.assertEqual(meta["KPackageStructure"], "KWin/Effect")
        self.assertEqual(meta["KPlugin"]["Id"], self.effect.name)
        self.assertEqual(meta["X-Plasma-API"], "javascript")
        xml = ET.parse(self.effect / "contents/config/main.xml")
        keys = {entry.get("name") for entry in xml.findall(".//{*}entry")}
        self.assertEqual(keys, set(self.invoke("--dry-run")["kwinrc"]["Effect-oodmotion"]))

    @unittest.skipUnless(shutil.which("node"), "JavaScript smoke test requires Node.js")
    def test_effect_signals(self):
        subprocess.run(["node", ROOT / "tests/test_kwin_effect.js", self.effect / "contents/code/main.js"],
                       check=True, timeout=10)


if __name__ == "__main__":
    unittest.main()
