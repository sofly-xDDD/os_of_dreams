"""Validate the GPU policy and effect switch using a fake KWin D-Bus."""
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch, Mock

ROOT = Path(__file__).resolve().parents[1]
MODULE = runpy.run_path(str(ROOT / "packages/ood-kwin/ood-refraction"))

class Refraction(unittest.TestCase):
    def test_renderer_policy(self):
        hw = MODULE["is_hardware"]
        self.assertTrue(hw("OpenGL renderer string: AMD Radeon RX 7600"))
        self.assertTrue(hw("OpenGL renderer string: virgl (Apple)"))
        self.assertFalse(hw("OpenGL renderer string: llvmpipe (LLVM 19)"))
        self.assertFalse(hw("unknown"))

    def test_physical_preset(self):
        p = MODULE["PRESET"]
        self.assertTrue(p["PhysicallyBasedRefraction"])
        self.assertFalse(p["FakeBlur"])
        self.assertEqual(1+p["RefractionStrength"]/20, 1.6)
        self.assertEqual(p["RefractionEdgeSize"]*10, 20)

    def verify_switch(self, mode, hardware, available=True, reduced=False):
        activate = MODULE["activate"]
        events = []
        active = {"blur"}
        def effect(method, name):
            events.append((method,name))
            if method == "unloadEffect":
                active.discard(name)
            if method == "loadEffect":
                if name == "glass":
                    self.assertNotIn("blur",active)
                    if not available:
                        return "false"
                active.add(name)
                return "true"
            return ""
        with tempfile.TemporaryDirectory() as tmp:
            with patch.dict(activate.__globals__, {
                "PLUGIN": Mock(is_file=lambda:True),
                "read": lambda *a: "0" if reduced else "1",
                "write": lambda *a: events.append(("write",a)),
                "loaded": lambda: active.copy(), "effect":effect,
                "kwin_info":lambda: f"OpenGL renderer string: {'virgl' if hardware else 'llvmpipe'}",
            }), patch.object(Path,"home",return_value=Path(tmp)):
                result = activate(mode)
        self.assertFalse({"blur","glass"} <= active)
        return result,active,events

    def test_hardware_replaces_stock_effect(self):
        result,active,events = self.verify_switch("auto", True)
        self.assertEqual(result,"glass")
        self.assertEqual(active,{"glass"})
        self.assertLess(events.index(("unloadEffect","blur")),events.index(("loadEffect","glass")))

    def test_software_and_failed_effect_fallback(self):
        for mode,hw,available in (("auto",False,True),("auto",True,False),("off",True,True)):
            result,active,_ = self.verify_switch(mode,hw,available)
            self.assertEqual(result,"blur")
            self.assertEqual(active,{"blur"})

    def test_force_vm_and_reduced_motion(self):
        result,active,_ = self.verify_switch("on",False)
        self.assertEqual(result,"glass")
        result,active,_ = self.verify_switch("on",True,reduced=True)
        self.assertEqual(result,"off")
        self.assertFalse(active)

if __name__ == "__main__":
    unittest.main()
