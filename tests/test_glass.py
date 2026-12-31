import json
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
DESKTOP = ROOT / "packages/ood-desktop"
INSTALLER = ROOT / "packages/ood-installer"


class Glass(unittest.TestCase):
    def test_asset_inventory_and_opacity(self):
        module = runpy.run_path(str(DESKTOP / "ood-glass-assets"))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            module["generate"](root, (DESKTOP / "glass-layout.js").read_text())
            themes = root / "usr/share/plasma/desktoptheme"
            self.assertEqual(len(list(themes.iterdir())), 8)
            for theme in themes.iterdir():
                self.assertEqual(json.loads((theme / "metadata.json").read_text())["KPlugin"]["Id"], theme.name)
                for svg in theme.rglob("*.svg"):
                    ids = [node.get("id") for node in ET.parse(svg).iter() if node.get("id")]
                    self.assertEqual(len(ids), len(set(ids)))
                    for pos in module["POS"]:
                        self.assertIn(pos, ids)
                        self.assertIn("mask-" + pos, ids)
            clear = themes / "DreamsGlassDayClear" / "widgets/panel-background.svg"
            solid = themes / "DreamsGlassDaySolid" / "widgets/panel-background.svg"
            self.assertIn('stop-opacity="0.52"', clear.read_text())
            self.assertIn('stop-opacity="1.0"', solid.read_text())

    def test_layout_native_components_and_preservation(self):
        subprocess.run(["node", str(ROOT / "tests/test_glass_layout.js")], cwd=ROOT, check=True)

    def test_control_uses_real_kde_without_resetting_layout(self):
        m = runpy.run_path(str(DESKTOP / "ood-glass-control"))
        with patch.dict(m["apply"].__globals__, {"call": unittest.mock.Mock()}) as env:
            m["apply"]("night", "frost", 10, "balanced")
            args = [entry.args for entry in env["call"].call_args_list]
            self.assertIn(("plasma-apply-desktoptheme", "DreamsGlassNightFrost"), args)
            self.assertIn(("plasma-apply-colorscheme", "DreamsGlassNight"), args)
            self.assertFalse(any("--resetLayout" in line for line in args))

    def test_installer_bundle_requires_signed_archives(self):
        m = runpy.run_path(str(INSTALLER / "ood_archinstall.py"))
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            for name in m["OOD"]:
                p = repo / (name + "-0.1-1-any.pkg.tar.zst")
                p.touch()
                Path(str(p) + ".sig").touch()
            self.assertEqual(len(m["archives"](repo)), 7)
            Path(str(p) + ".sig").unlink()
            with self.assertRaises(RuntimeError):
                m["archives"](repo)

    def test_target_guard_rejects_host(self):
        m = runpy.run_path(str(INSTALLER / "ood_archinstall.py"))
        with self.assertRaises(RuntimeError):
            m["target_guard"](Path("/"))

    def test_copy_defaults_preserves_existing_settings(self):
        m = runpy.run_path(str(INSTALLER / "ood_archinstall.py"))
        with tempfile.TemporaryDirectory() as tmp:
            src, dst = Path(tmp) / "src", Path(tmp) / "dst"
            src.mkdir(); dst.mkdir()
            (src / "keep").write_text("new")
            (dst / "keep").write_text("old")
            (src / "add").write_text("added")
            m["copy_defaults"](src, dst)
            self.assertEqual((dst / "keep").read_text(), "old")
            self.assertEqual((dst / "add").read_text(), "added")

if __name__ == "__main__":
    unittest.main()
