"""Private roots and simulated sessions only. Never invoke a disk backend."""
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "packages/ood-installer"
INSTALL = runpy.run_path(str(PACKAGE / "ood-install"))
OOBE = runpy.run_path(str(PACKAGE / "ood-oobe"))


class Installer(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "image root"
        subprocess.run(["bash", PACKAGE / "install.sh", self.root], check=True)
        self.bin = self.root / "usr/bin"
        self.manifest = self.root / "etc/os-of-dreams/install-manifest.json"
        self.home = self.root / "home"
        self.state = self.home / ".local/state/os_of_dreams"
        self.done = self.state / "oobe.done"

    def install(self, *args, valid=True):
        cmd = [sys.executable, self.bin / "ood-install", "--target", "/dev/nvme0n1p2",
               "--username", "alex", "--size-gib", "64", "--manifest-dir", self.manifest.parent, *args]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        if valid:
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.manifest.exists())

    def test_plan_and_manifest(self):
        plan = self.install("--dry-run", "--timezone", "Europe/Moscow", "--layout", "ru")
        self.assertFalse(self.manifest.parent.exists())
        self.assertEqual(plan["filesystem"], "btrfs")
        self.assertEqual(plan["headroom_bytes"], 36 * 1024 ** 3)
        self.assertEqual(plan["device"]["type"], "simulation")
        saved = self.install("--plan-only", "--timezone", "Europe/Moscow", "--layout", "ru")
        self.assertEqual(saved, plan)
        self.assertEqual(json.loads(self.manifest.read_text()), plan)
        disk = self.install("--target", "/dev/vda", "--fs", "ext4")
        self.assertEqual(disk["required_bytes"], 27 * 1024 ** 3)

    def test_invalid_plans(self):
        for key, value in (("--target", "/dev/sda;echo"), ("--target", "/dev/loop0"),
                           ("--size-gib", "8"), ("--username", "root"), ("--username", "bad name"),
                           ("--layout", "unknown"), ("--timezone", "Bad/Unknown"), ("--fs", "fat32")):
            with self.subTest(key=key):
                self.install(key, value, valid=False)

    def test_execute_guards(self):
        self.install("--execute", valid=False)
        self.install("--exec", valid=False)
        self.install("--execute", "--dry-run", valid=False)
        self.install("--execute", "--plan-only", valid=False)
        args = ["ood-install", "--execute", "--username", "alex", "--target", "/dev/vda"]
        with patch.object(sys, "argv", args), patch("os.geteuid", return_value=1000), \
                patch("subprocess.run") as run, self.assertRaises(ValueError):
            INSTALL["main"]()
        run.assert_not_called()

    def test_confirmation_and_device_recheck(self):
        main = INSTALL["main"]
        argv = ["ood-install", "--username", "alex", "--target", "/dev/vda",
                "--manifest-dir", str(self.manifest.parent), "--execute"]
        with patch.dict(main.__globals__, guard=Mock(), plan=Mock(side_effect=[{}, {}, {"changed": True}])), \
                patch.object(sys, "argv", argv), patch("sys.stdout", new=io.StringIO()), \
                patch("builtins.input", side_effect=["/dev/vdb", "/dev/vda"]), patch("subprocess.run") as run:
            with self.assertRaises(ValueError):
                main()
            with self.assertRaises(ValueError):
                main()
            run.assert_not_called()

    def test_busy_children_rejected(self):
        disk = {"type": "disk", "path": "/dev/sda", "size": 1 << 37, "ro": False,
                "mountpoints": [None], "children": [{"type": "part", "ro": False, "mountpoints": ["/"]}]}
        with patch("subprocess.run") as run:
            run.return_value.stdout = json.dumps({"blockdevices": [disk]})
            with self.assertRaises(ValueError):
                INSTALL["inspect"]("/dev/sda")
            self.assertEqual(run.call_args.args[0][0], "/usr/bin/lsblk")
            disk["children"] = []
            run.return_value.stdout = json.dumps({"blockdevices": [disk]})
            self.assertEqual(INSTALL["inspect"]("/dev/sda")["size"], 1 << 37)

    def oobe(self, *args, active=True, failure=None, prompts=None):
        main = OOBE["main"]
        dialog = Mock(side_effect=prompts)
        with patch.dict(os.environ, {"HOME": str(self.home)}, clear=True), \
                patch.object(sys, "argv", ["ood-oobe", *map(str, args)]), \
                patch.dict(main.__globals__, session=lambda: active, dialog=dialog), \
                patch("shutil.which", return_value="/mock"), patch("sys.stdout", new=io.StringIO()), \
                patch("sys.stderr", new=io.StringIO()), patch("subprocess.run", side_effect=failure) as run:
            main()
            return run.call_args_list

    def test_first_login(self):
        prefix = self.home / "My prefixes"
        calls = self.oobe(prompts=["nvidia-open", "umu-run", str(prefix), "dark", "preset",
                                   "reduced", "", ""])
        self.assertTrue(self.done.exists())
        self.assertEqual(calls[0].args[0], ["ood-m3-apply", "--preset", "dark"])
        self.assertEqual(calls[1].args[0], ["ood-kwin-apply", "--profile", "reduced", "--reduced-motion"])
        env = (self.home / ".config/environment.d/93-ood-oobe.conf").read_text()
        self.assertIn("OOD_WINDOWS_RUNNER=umu-run", env)
        self.assertIn("OOD_GPU_PROFILE=nvidia-open", env)
        self.assertIn(f'OOD_PREFIX_ROOT="{prefix}"', env)
        self.assertEqual(self.oobe(), [])

    def test_dry_run(self):
        calls = self.oobe("--dry-run", "--theme", "dark", "--motion", "snappy")
        self.assertFalse(self.home.exists())
        self.assertEqual(len(calls), 2)
        for call in calls:
            self.assertIn("--dry-run", call.args[0])

    def test_wallpaper(self):
        image = self.root / "photo test.png"
        image.touch()
        calls = self.oobe("--apply", "--theme", "dark", "--wallpaper", image, "--motion", "expressive")
        self.assertEqual(calls[0].args[0], ["ood-m3-apply", str(image.resolve())])
        self.assertEqual(calls[0].kwargs["env"]["OOD_COLOR_SCHEME"], "dark")
        self.assertIn("--no-reduced-motion", calls[1].args[0])
        self.assertEqual(calls[2].args[0], ["plasma-apply-wallpaperimage", str(image.resolve())])

    def test_no_session_or_failed_apply(self):
        self.assertEqual(self.oobe(active=False), [])
        self.assertFalse(self.home.exists())
        with self.assertRaises(ValueError):
            self.oobe("--apply", "--prefix-root", "relative")
        with self.assertRaises(subprocess.CalledProcessError):
            self.oobe("--apply", failure=subprocess.CalledProcessError(1, "ood-m3-apply"))
        self.assertFalse(self.done.exists())
        self.oobe("--apply")
        self.assertTrue(self.done.exists())


if __name__ == "__main__":
    unittest.main()
