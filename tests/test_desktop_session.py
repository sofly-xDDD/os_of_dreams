"""Check the profile, package payload and session startup without a real display."""
import configparser
import os
from pathlib import Path
import runpy
import stat
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "packages/ood-desktop"
PROGRAM = PACKAGE / "ood-desktop-session"
DEFAULTS = PACKAGE / "plasmamobilerc"


def read_config(path):
    ini = configparser.ConfigParser(interpolation=None)
    ini.optionxform = str
    with path.open(encoding="utf-8") as contents:
        ini.read_file(contents)
    return ini


class DesktopSession(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name) / "config"
        self.module = runpy.run_path(str(PROGRAM))

    def test_seed_only_once(self):
        seed = self.module["seed_defaults"]
        self.assertTrue(seed(self.directory, DEFAULTS))
        config = self.directory / "plasmamobilerc"
        self.assertEqual(config.read_bytes(), DEFAULTS.read_bytes())
        self.assertEqual(stat.S_IMODE(config.stat().st_mode), 0o600)
        config.write_text("[General]\nconvergenceModeEnabled=false\n")
        self.assertFalse(seed(self.directory, DEFAULTS))
        self.assertEqual(config.read_text(), "[General]\nconvergenceModeEnabled=false\n")

    def test_no_follow_dangling_symlink(self):
        self.directory.mkdir()
        target = self.directory / "not-created"
        config = self.directory / "plasmamobilerc"
        config.symlink_to(target)
        self.assertFalse(self.module["seed_defaults"](self.directory, DEFAULTS))
        self.assertTrue(config.is_symlink())
        self.assertFalse(target.exists())

    def test_launch_after_seed(self):
        main = self.module["main"]
        execv = main.__globals__["os"].execv
        def verify_exec(binary, arguments):
            self.assertEqual(binary, "/usr/lib/plasma-dbus-run-session-if-needed")
            self.assertEqual(arguments, [binary, "/usr/bin/startplasmamobile"])
            self.assertEqual((self.directory / "plasmamobilerc").read_bytes(),
                             DEFAULTS.read_bytes())
        original_seed = main.__globals__["seed_defaults"]
        with patch.dict(os.environ, {"XDG_CONFIG_HOME": str(self.directory)}), \
             patch.dict(main.__globals__, {"seed_defaults": lambda p: original_seed(p, DEFAULTS)}), \
             patch.object(os, "execv", side_effect=verify_exec) as mocked:
            main()
            mocked.assert_called_once()
        self.assertIs(os.execv, execv)

    def test_defaults_are_desktop_not_phone(self):
        ini = read_config(DEFAULTS)
        general = ini["General"]
        self.assertTrue(general.getboolean("convergenceModeEnabled"))
        self.assertTrue(general.getboolean("gesturePanelEnabled"))
        self.assertFalse(general.getboolean("navigationPanelEnabled"))
        self.assertFalse(general.getboolean("autoHidePanelsEnabled"))
        self.assertTrue(ini["InitialStart"].getboolean("wizardRun"))
        qs = ini["QuickSettings"]
        self.assertEqual(qs.getint("quickSettingsColumns"), 4)
        enabled = qs["enabledQuickSettings"].split(",")
        disabled = qs["disabledQuickSettings"].split(",")
        self.assertEqual(len(enabled), len(set(enabled)))
        self.assertFalse(set(enabled) & set(disabled))
        self.assertEqual(enabled[0], "org.kde.plasma.quicksetting.wifi")
        self.assertIn("org.kde.plasma.quicksetting.settingsapp", enabled)
        self.assertIn("org.kde.plasma.quicksetting.docked", enabled)

    def test_experimental_ci_has_safe_artifact_name(self):
        import yaml
        workflow = yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text())
        self.assertIn("feat/android-desktop", workflow["on"]["push"]["branches"])
        archiso = workflow["jobs"]["archiso"]
        self.assertIn("refs/heads/feat/android-desktop", archiso["if"])
        self.assertIn("github.event_name != 'pull_request'", archiso["if"])
        with tempfile.TemporaryDirectory() as output:
            result = Path(output) / "output"
            step = next(s for s in archiso["steps"] if s.get("id") == "archive")
            subprocess.run(["bash", "-eu", "-c", step["run"]], check=True,
                           env={**os.environ, "GITHUB_REF_NAME": "feat/android-desktop",
                                "GITHUB_SHA": "abc", "GITHUB_OUTPUT": str(result)})
            self.assertEqual(result.read_text(), "name=os_of_dreams-feat-android-desktop-abc\n")
        upload = next(s for s in archiso["steps"] if s.get("uses", "").startswith("actions/upload-artifact"))
        self.assertEqual(upload["with"]["name"], "${{ steps.archive.outputs.name }}")

    def test_profile_keeps_recovery_session_and_app_support(self):
        session = read_config(PACKAGE / "ood-desktop.desktop")["Desktop Entry"]
        self.assertEqual(session["Exec"], "/usr/bin/ood-desktop-session")
        self.assertEqual(session["TryExec"], session["Exec"])
        self.assertEqual(session["DesktopNames"], "KDE")
        sddm = read_config(ROOT / "profile/airootfs/etc/sddm.conf.d/live.conf")
        self.assertEqual(sddm["Autologin"]["Session"], "ood-desktop.desktop")
        packages = set((ROOT / "profile/packages.x86_64").read_text().splitlines())
        self.assertTrue({"plasma-mobile", "plasma-settings", "plasma-desktop",
                         "kwin", "sddm", "wine", "umu-launcher",
                         "xdg-desktop-portal-kde", "ttf-roboto"} <= packages)
        self.assertIn("ood-desktop", (ROOT / "build.sh").read_text())


if __name__ == "__main__":
    unittest.main()
