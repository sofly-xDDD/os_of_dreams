"""Pure installer tests. No real disks, partitioning, privileged operations or GUI."""
import copy
import importlib.machinery
import importlib.util
import pathlib
import os
import sys
from types import ModuleType, SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

ROOT = pathlib.Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "packages/ood-installer"


def load(name, file):
    loader = importlib.machinery.SourceFileLoader(name, str(PACKAGE / file))
    spec = importlib.util.spec_from_loader(name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


installer = load("installer", "ood-install-live")
plugin = load("ood_archinstall", "ood_archinstall.py")


def disk():
    return {"name": "vda", "type": "disk", "path": "/dev/vda", "size": 64 * 2**30,
            "serial": "disk-a", "wwn": None, "maj:min": "253:0", "log-sec": 512,
            "ro": False, "mountpoints": [None], "children": [
                {"type": "part", "path": "/dev/vda1", "size": 2**30, "ro": False,
                 "mountpoints": [None], "maj:min": "253:1"}]}


def request(node):
    return {"disk": installer.disk_identity(node), "confirm": node["path"], "erase": True,
            "username": "alex", "hostname": "dreams", "password": "do-not-print",
            "layout": "de", "timezone": "Europe/Berlin", "filesystem": "ext4"}


class InstallerTests(unittest.TestCase):
    def test_select_unmounted_whole_disk(self):
        node = disk()
        self.assertEqual(installer.eligible_disks({"blockdevices": [node]}), [node])
        for mutation in (
            lambda d: d.update(type="part"),
            lambda d: d.update(type="loop"),
            lambda d: d.update(ro=True),
            lambda d: d.update(size=16 * 2**30),
            lambda d: d.update(mountpoints=["/run/archiso/bootmnt"]),
            lambda d: d["children"][0].update(mountpoints=["/"]),
            lambda d: d["children"][0].update(mountpoints=["[SWAP]"]),
            lambda d: d["children"].append({"type": "crypt", "ro": False, "mountpoints": [None]}),
        ):
            changed = copy.deepcopy(node)
            mutation(changed)
            self.assertEqual(installer.eligible_disks({"blockdevices": [changed]}), [])

    def test_explicit_confirmation_and_remapped_drive(self):
        node = disk()
        data = request(node)
        self.assertEqual(installer.validate_request(data, [node]), node)
        for key, value in (("confirm", "/dev/vdb"), ("erase", False), ("username", "root"),
                           ("password", "short"), ("timezone", "../etc/shadow"),
                           ("layout", "other"), ("filesystem", "ntfs")):
            invalid = dict(data, **{key: value})
            with self.assertRaises(ValueError):
                installer.validate_request(invalid, [node])
        changed = copy.deepcopy(node)
        changed["serial"] = "different"
        with self.assertRaises(ValueError):
            installer.validate_request(data, [changed])

    def test_config_uefi_and_bios(self):
        node = disk()
        for uefi in (True, False):
            cfg = installer.make_config(request(node), node, uefi=uefi)
            mod = cfg["disk_config"]["device_modifications"][0]
            self.assertTrue(mod["wipe"])
            self.assertEqual(mod["device"], "/dev/vda")
            boot, root = mod["partitions"]
            self.assertEqual(boot["mountpoint"], "/boot")
            self.assertEqual(boot["fs_type"], "fat32")
            self.assertEqual("esp" in boot["flags"], uefi)
            self.assertEqual(boot["start"]["value"] + boot["size"]["value"], root["start"]["value"])
            self.assertLess(root["start"]["value"] + root["size"]["value"], node["size"] // 2**20)
            self.assertEqual(root["mountpoint"], "/")
            self.assertEqual(cfg["bootloader_config"]["bootloader"], "Grub")
            self.assertEqual(cfg["network_config"], {"type": "nm"})
            self.assertNotIn("do-not-print", str(cfg))
            self.assertIn("gdm", cfg["services"])
            self.assertIn("multilib", cfg["mirror_config"]["optional_repositories"])

    def test_password_hash_no_plaintext_crosses_sudo(self):
        node = disk()
        data = request(node)
        secret = data.pop("password")
        data["enc_password"] = installer.hash_password(secret)
        self.assertNotIn(secret, str(data))
        self.assertEqual(installer.validate_request(data, [node], encrypted=True), node)
        with self.assertRaises(ValueError):
            installer.validate_request(dict(data, enc_password=secret), [node], encrypted=True)

    @unittest.skipUnless(os.environ.get("OOD_TEST_ARCHINSTALL_API") == "1",
                         "run in an Arch 4.5 container with OOD_TEST_ARCHINSTALL_API=1")
    def test_archinstall_real_model_parser_with_mock_device(self):
        # Replace the device handler module before importing archinstall models.
        # This avoids real block-device enumeration and all disk operations.
        stub = ModuleType("archinstall.lib.disk.device_handler")
        fake = SimpleNamespace()
        stub.device_handler = fake
        with patch.dict(sys.modules, {"archinstall.lib.disk.device_handler": stub}):
            from archinstall.lib.models.device import PartitionTable, SectorSize, Size, Unit
            from archinstall.lib.models.bootloader import Bootloader
            from archinstall.lib.args import ArchConfig, Arguments
            from archinstall.lib.version import get_version
            self.assertRegex(get_version(), r"^4\.5(?:\.\d+)?$")
            node = disk()
            data = request(node)
            data["enc_password"] = installer.hash_password(data.pop("password"))
            fake.get_device = lambda path: SimpleNamespace(device_info=SimpleNamespace(
                path=path, total_size=Size(64, Unit.GiB, SectorSize(512, Unit.B))))
            for uefi, table in ((True, PartitionTable.GPT), (False, PartitionTable.MBR)):
                fake.partition_table = table
                cfg = installer.make_config(data, node, uefi=uefi)
                creds = {"users": [{"username": data["username"], "enc_password": data["enc_password"],
                                     "sudo": True, "groups": []}]}
                parsed = ArchConfig.from_config(cfg | creds, Arguments(silent=True))
                self.assertEqual(parsed.bootloader_config.bootloader, Bootloader.Grub)
                self.assertEqual(len(parsed.disk_config.device_modifications), 1)
                mod = parsed.disk_config.device_modifications[0]
                self.assertEqual(str(mod.device_path), node["path"])
                self.assertEqual(str(mod.get_root_partition().mountpoint), "/")
                self.assertEqual(parsed.auth_config.users[0].username, data["username"])

    def test_live_only_autostart(self):
        with patch.object(installer, "live_session", return_value=False), patch(
                "sys.argv", ["ood-install-live", "--autostart"]), patch.object(installer, "gui") as gui:
            self.assertEqual(installer.main(), 0)
            gui.assert_not_called()
        with patch.object(installer, "live_session", return_value=False), patch(
                "sys.argv", ["ood-install-live", "--backend"]), patch("subprocess.run") as run:
            with self.assertRaises(RuntimeError):
                installer.main()
            run.assert_not_called()

    def test_signed_bundle(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = pathlib.Path(tmp)
            for name in plugin.OOD:
                pkg = repo / (name + "-1.0-1-any.pkg.tar.zst")
                pkg.touch()
                pathlib.Path(str(pkg) + ".sig").touch()
            self.assertEqual(len(plugin.archives(repo)), len(plugin.OOD))
            bad = repo / (plugin.OOD[0] + "-1.0-1-any.pkg.tar.zst.sig")
            bad.unlink()
            with self.assertRaises(RuntimeError):
                plugin.archives(repo)

    def test_target_guard_never_host(self):
        with self.assertRaises(RuntimeError):
            plugin.target_guard(pathlib.Path("/"))


if __name__ == "__main__":
    unittest.main()
