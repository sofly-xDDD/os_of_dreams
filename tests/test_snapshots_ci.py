"""No host snapshots, root privileges, Arch installation or network needed."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import runpy
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "packages/ood-snapshots"
PROGRAM = PACKAGE / "ood-snapshot"
WORKFLOW = ROOT / ".github/workflows/ci.yml"


def workflow():
    try:
        import yaml
    except ImportError:
        # macOS development environment provides Psych with Ruby.
        cmd = ["ruby", "-ryaml", "-rjson", "-e",
               "puts JSON.generate(YAML.safe_load(File.read(ARGV[0])))", WORKFLOW]
        return json.loads(subprocess.check_output(cmd))
    return yaml.safe_load(WORKFLOW.read_text())


class Snapshots(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.config = self.root / "root"
        self.config.write_text('SUBVOLUME="/"\nFSTYPE="btrfs"\n')
        self.state = self.root / "run"
        self.main = runpy.run_path(str(PROGRAM))["main"]
        self.read = Mock()
        self.enter = contextlib.ExitStack()
        self.addCleanup(self.enter.close)
        self.enter.enter_context(patch.dict(self.main.__globals__, CONFIG=self.config,
                                          STATE=self.state, read=self.read))
        self.enter.enter_context(patch("shutil.which", return_value="/mock"))
        self.enter.enter_context(patch("os.geteuid", return_value=0))
        self.enter.enter_context(patch("os.getppid", return_value=123))
        self.enter.enter_context(patch("subprocess.run", side_effect=AssertionError("unexpected command")))

    def invoke(self, *args):
        with patch.object(sys, "argv", ["ood-snapshot", *args]), contextlib.redirect_stdout(io.StringIO()) as out:
            self.main()
        return out.getvalue().strip()

    def test_dry_runs_are_offline(self):
        for args in (["create"], ["create", "--phase", "pre"], ["list"], ["rollback-plan", "42"]):
            result = json.loads(self.invoke("--dry-run", *args))
            self.assertEqual(result["status"], "dry-run")
        self.read.assert_not_called()
        self.assertFalse(self.state.exists())

    def test_non_btrfs_noop(self):
        for fs in ("ext4", "overlay", "tmpfs"):
            self.read.return_value = fs
            for args in (["create", "--phase", "pre"], ["create", "--phase", "post"],
                         ["list"], ["rollback-plan", "4"]):
                result = json.loads(self.invoke(*args))
                self.assertEqual(result["status"], "skipped")
                self.assertIn("Btrfs", result["reason"])
        self.assertTrue(all(call.args[0] == "findmnt" for call in self.read.call_args_list))
        self.assertFalse(self.state.exists())

    def test_no_or_wrong_config(self):
        self.read.return_value = "btrfs"
        self.config.unlink()
        self.assertEqual(json.loads(self.invoke("create"))["status"], "skipped")
        self.config.write_text('SUBVOLUME="/home"\nFSTYPE="btrfs"\n')
        self.assertEqual(json.loads(self.invoke("create"))["status"], "skipped")
        self.assertEqual(self.read.call_count, 2)

    def test_pre_post_pair(self):
        self.read.side_effect = ["btrfs", "31", "btrfs", "32"]
        self.assertEqual(json.loads(self.invoke("create", "--phase", "pre"))["pre"], "31")
        self.assertEqual(json.loads(self.invoke("create", "--phase", "post")),
                         {"status": "created", "pre": "31", "post": "32"})
        for index in (1, 3):
            cmd = self.read.call_args_list[index].args
            self.assertIn("--read-only", cmd)
            self.assertIn("number", cmd)
        self.assertEqual(self.read.call_args.args[-2:], ("--pre-number", "31"))
        self.assertFalse((self.state / "pending").exists())

    def test_unmatched_and_failed_transactions(self):
        self.read.return_value = "btrfs"
        self.assertEqual(json.loads(self.invoke("create", "--phase", "post"))["status"], "skipped")
        marker = self.state / "pending"
        marker.write_text("999 45")
        self.assertEqual(json.loads(self.invoke("create", "--phase", "post"))["status"], "skipped")
        self.read.side_effect = ["btrfs", subprocess.CalledProcessError(1, ["snapper"])]
        with self.assertRaises(subprocess.CalledProcessError):
            self.invoke("create", "--phase", "pre")
        self.assertFalse(marker.exists())

    def test_single_and_list(self):
        self.read.side_effect = ["btrfs", "18", "btrfs", "18 | single"]
        self.assertEqual(json.loads(self.invoke("create"))["single"], "18")
        self.assertEqual(self.invoke("list"), "18 | single")
        self.assertIn("list", self.read.call_args.args)

    def test_plan_never_switches_root(self):
        for bad in ("0", "../4", "10;echo"):
            with self.assertRaises(ValueError):
                self.invoke("rollback-plan", bad)
        self.read.assert_not_called()
        self.read.side_effect = ["btrfs", "0\n12\n21", "ro=true"]
        plan = json.loads(self.invoke("rollback-plan", "12"))
        self.assertTrue(plan["verified"])
        self.assertEqual(plan["source"], "/.snapshots/12/snapshot")
        self.assertTrue(plan["steps"])
        self.assertEqual([call.args[0] for call in self.read.call_args_list],
                         ["findmnt", "snapper", "btrfs"])
        self.assertIn("list", self.read.call_args_list[1].args)
        self.assertEqual(self.read.call_args.args[1:3], ("property", "get"))

    def test_unknown_or_writable_snapshot(self):
        self.read.side_effect = ["btrfs", "0\n10", "btrfs", "0\n1", "ro=false"]
        for _ in range(2):
            with self.assertRaises(ValueError):
                self.invoke("rollback-plan", "1")


class Release(unittest.TestCase):
    def test_workflow(self):
        ci = workflow()
        self.assertIn("pull_request", ci["on"])
        self.assertIn("v0.*.*", ci["on"]["push"]["tags"])
        self.assertEqual(ci["permissions"], {"contents": "read"})
        checks, arch = ci["jobs"]["checks"], ci["jobs"]["archiso"]
        self.assertEqual(arch["needs"], "checks")
        self.assertIn("!= 'pull_request'", arch["if"])
        for job in (checks, arch):
            for step in job["steps"]:
                if "run" in step:
                    subprocess.run(["bash", "-n"], input=step["run"], text=True, check=True)
        checks_steps = json.dumps(checks["steps"])
        arch_steps = json.dumps(arch["steps"])
        for value in ("ci/check.sh", "actionlint", "PyYAML", "Pillow"):
            self.assertIn(value, checks_steps)
        self.assertNotIn("--privileged", checks_steps)
        for value in ("archlinux:base-devel", "linux/amd64", "ci/arch-build.sh",
                      "actions/cache@", "actions/upload-artifact@", "out/*.iso", "out/*.iso.sha256",
                      "sha256sum -c", "git merge-base --is-ancestor HEAD origin/main"):
            self.assertIn(value, arch_steps)
        script = (ROOT / "ci/arch-build.sh").read_text()
        for value in ("makepkg --verifysource", "makepkg --nodeps --check", "repo-add --sign",
                      "pacman-key --verify", "./build.sh --local-repo", "pkglist.x86_64.txt"):
            self.assertIn(value, script)
        self.assertNotIn("SigLevel = Never", (ROOT / "build.sh").read_text())

    def test_hooks(self):
        hooks = sorted(PACKAGE.glob("*.hook"))
        self.assertEqual(len(hooks), 2)
        for hook, phase in zip(hooks, ("pre", "post")):
            lines = hook.read_text().splitlines()
            for operation in ("Install", "Upgrade", "Remove"):
                self.assertIn("Operation = " + operation, lines)
            self.assertIn("Target = *", lines)
            self.assertIn("When = " + phase.title() + "Transaction", lines)
            self.assertIn("Exec = /usr/bin/ood-snapshot create --phase " + phase, lines)
            self.assertNotIn("AbortOnFail", lines)

    def test_package_integrity_and_installers(self):
        packages = sorted((ROOT / "packages").glob("ood-*"))
        self.assertGreaterEqual(len(packages), 4)
        for package in packages:
            with self.subTest(package=package.name), tempfile.TemporaryDirectory() as tmp:
                stage = Path(tmp) / "stage with spaces"
                pkgdir = Path(tmp) / "pkg"
                srcdir = Path(tmp) / "src"
                srcdir.mkdir()
                for script in ("PKGBUILD", "install.sh"):
                    subprocess.run(["bash", "-n", "--", package / script], check=True)
                info = subprocess.check_output(["bash", "-eu", "-c", """
                    source ./PKGBUILD
                    [[ $pkgname == "$1" && ${#source[@]} -eq ${#sha256sums[@]} ]]
                    for i in "${!source[@]}"; do
                        printf '%s  %s\\n' "${sha256sums[$i]}" "${source[$i]}"
                    done
                """, "metadata", package.name], cwd=package, text=True)
                sources = {}
                for line in info.splitlines():
                    digest, name = line.split("  ", 1)
                    self.assertEqual(name, Path(name).name)
                    self.assertEqual(hashlib.sha256((package / name).read_bytes()).hexdigest(), digest, name)
                    sources[name] = digest
                    (srcdir / name).symlink_to(package / name)
                self.assertIn("install.sh", sources)
                self.assertIn(package.name, (ROOT / "build.sh").read_text())
                subprocess.run(["bash", package / "install.sh", stage], check=True)
                subprocess.run(["bash", "-eu", "-c",
                                'source ./PKGBUILD; srcdir=$1; pkgdir=$2; cd "$srcdir"; package',
                                "package", srcdir, pkgdir], cwd=package, check=True)

                def inventory(base):
                    return {str(p.relative_to(base)): (p.read_bytes(), stat.S_IMODE(p.stat().st_mode))
                            for p in base.rglob("*") if p.is_file()}

                payload = inventory(stage)
                self.assertEqual(payload, inventory(pkgdir))
                self.assertTrue(any(name.startswith("usr/bin/") for name in payload))
                for name, (_, mode) in payload.items():
                    self.assertEqual(mode, 0o755 if name.startswith("usr/bin/") else 0o644)
                if package == PACKAGE:
                    for hook in PACKAGE.glob("*.hook"):
                        self.assertIn("usr/share/libalpm/hooks/" + hook.name, payload)


if __name__ == "__main__":
    unittest.main()
