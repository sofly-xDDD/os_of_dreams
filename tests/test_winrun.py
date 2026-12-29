"""Smoke tests on a staged installation. No Wine, VM or network required."""
from concurrent.futures import ThreadPoolExecutor
from configparser import ConfigParser
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "packages/ood-windows"
MOCK = '''#!/usr/bin/env python3
import json, os, sys, time
from pathlib import Path
args = sys.argv[1:]
prefix = Path(os.environ["WINEPREFIX"])
with (Path.home() / "calls").open("a") as out:
    print(json.dumps([str(prefix), args, os.environ["MESA_SHADER_CACHE_DIR"]]), file=out)
if args in (["wineboot", "-i"], [""]):
    time.sleep(0.05)
    if os.getenv("FAIL_INIT"):
        sys.exit(5)
    (prefix / "drive_c/windows/system32").mkdir(parents=True)
    (prefix / "drive_c/windows/system32/msiexec.exe").touch()
    sys.exit(0)
elif args[0].endswith("msiexec.exe"):
    assert Path(args[0]).exists()
sys.exit(int(os.getenv("RUN_EXIT", "0")))
'''


class Launcher(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name).resolve()
        self.stage = self.home / "staged root"
        subprocess.run(["bash", PACKAGE / "install.sh", self.stage], check=True)
        self.bin = self.stage / "usr/bin"
        self.app = self.home / "Пример $(false) setup.EXE"
        self.app.touch()
        self.log = self.home / ".local/state/os_of_dreams/winrun.log"
        self.env = dict(HOME=str(self.home), PATH=f"{self.bin}:{os.environ['PATH']}")
        for name in ("wine", "umu-run", "fake wine"):
            script = self.bin / name
            script.write_text(MOCK)
            script.chmod(0o755)

    def invoke(self, *args, tool="ood-winrun", code=0, **env):
        result = subprocess.run([self.bin / tool, *args], env={**self.env, **env},
                                capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, code, result.stderr)
        return result

    def calls(self):
        return [json.loads(row) for row in (self.home / "calls").read_text().splitlines()]

    def test_isolation_reuse_and_installed_app(self):
        other = self.home / "other" / self.app.name
        other.parent.mkdir()
        other.touch()
        prefix = Path(self.invoke(self.app, tool="ood-wininit").stdout.strip())
        self.assertEqual(prefix.parent, self.home / ".local/share/os_of_dreams/prefixes")
        self.invoke("--", self.app)
        installed = prefix / "drive_c/Installed.exe"
        installed.touch()
        self.invoke(installed)
        self.invoke(other)
        init, first, second, new, third = self.calls()
        self.assertEqual(init[1], ["wineboot", "-i"])
        self.assertEqual(first[1], [str(self.app)])
        self.assertEqual(second[0], first[0])
        self.assertNotEqual(first[0], third[0])
        self.assertEqual(new[2], init[2])
        self.assertIn("exit=0", self.log.read_text())

    def test_msi(self):
        msi = self.app.with_suffix(".MsI")
        msi.touch()
        root = self.home / "custom prefixes"
        self.invoke(msi, OOD_PREFIX_ROOT=str(root), OOD_WINDOWS_RUNNER=str(self.bin / "fake wine"))
        prefix, args, _ = self.calls()[-1]
        self.assertEqual(Path(prefix).parent, root)
        self.assertEqual(args, ["msiexec", "/i", "Z:" + str(msi).replace("/", "\\")])
        self.invoke(msi, OOD_WINDOWS_RUNNER="umu-run")
        init, run = self.calls()[-2:]
        self.assertEqual(init[1], [""])
        self.assertEqual(run[1], [run[0] + "/drive_c/windows/system32/msiexec.exe", *args[1:]])

    def test_vm_never_launches(self):
        result = self.invoke("--fallback-vm", self.app, code=3)
        self.assertIn("VM не настроена", result.stderr)
        (self.bin / "winapps").symlink_to(self.bin / "wine")
        result = self.invoke("--fallback-vm", self.app, code=3)
        self.assertIn("winapps", result.stderr)
        self.assertFalse((self.home / "calls").exists())

    def test_errors_and_retry(self):
        invalid = self.home / "file.txt"
        invalid.touch()
        self.invoke(invalid, code=1)
        self.invoke(self.home / "absent.exe", code=1)
        self.invoke(self.app, code=1, OOD_WINDOWS_RUNNER="missing-runner-ood")
        self.invoke(self.app, code=1, FAIL_INIT="yes")
        self.invoke(self.app, code=42, RUN_EXIT="42")
        failure, retry, run = self.calls()
        self.assertEqual(failure, retry)
        self.assertEqual(run[0], failure[0])
        self.assertIn("exit=42", self.log.read_text())

    def test_parallel_initialization(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(self.invoke, [self.app, self.app]))
        self.assertEqual([c[1] for c in self.calls()], [
            ["wineboot", "-i"], [str(self.app)], [str(self.app)]])

    def test_desktop(self):
        config = ConfigParser(interpolation=None)
        config.read([self.stage / "usr/share/applications/ood-winrun.desktop",
                     ROOT / "profile/airootfs/etc/xdg/mimeapps.list"])
        entry = config["Desktop Entry"]
        self.assertEqual(entry["Exec"], "/usr/bin/ood-winrun -- %f")
        defaults = config["Default Applications"]
        self.assertEqual(set(entry["MimeType"].strip(";").split(";")), set(defaults))
        self.assertEqual(set(defaults.values()), {"ood-winrun.desktop;"})
        self.assertTrue((self.stage / "etc/environment.d/90-os-of-dreams.conf").exists())


if __name__ == "__main__":
    unittest.main()
