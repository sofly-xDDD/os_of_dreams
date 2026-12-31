import pathlib
import subprocess
import unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
class Arm64Profile(unittest.TestCase):
    def test_native_package_selection(self):
        packages=set((ROOT/"profile/arm64/packages.txt").read_text().splitlines())
        self.assertTrue({"linux-aarch64","archlinuxarm-keyring","grub","gnome-shell","gnome-initial-setup","gdm","mesa","vulkan-virtio","spice-vdagent","zram-generator"}<=packages)
        self.assertFalse(any(p.startswith(("lib32-","plasma","kwin","vulkan-intel","vulkan-radeon","wine","ood-bottles")) for p in packages if not p.startswith("#")))
    def test_guard_and_provenance(self):
        build=(ROOT/"ci/arm64-build.sh").read_text()
        self.assertIn('RUNNER_ENVIRONMENT',build)
        self.assertIn('68B3537F39A313B3E574D06777193F152BDBE6A6',build)
        self.assertIn('losetup -n -O BACK-FILE',build)
        self.assertIn('arm64-efi',build)
        self.assertIn('cgroup_disable=cpuacct',build)
        self.assertIn('qemu-img convert',build)
        self.assertNotIn('ood-arm-ci-probe',build)
        test=(ROOT/"ci/arm64-test.sh").read_text()
        self.assertLess(test.index('qemu-img convert'),test.index('ood-arm-ci-probe'))
        self.assertIn('sha256sum -c',test)
        subprocess.run(["bash","-n",str(ROOT/"ci/arm64-test.sh")],check=True)
        self.assertIn('passwd -l root',build)
        self.assertIn('InitialSetupEnable=True',build)
        subprocess.run(["bash","-n",str(ROOT/"ci/arm64-build.sh")],check=True)
    def test_cold_boot_no_kernel_bypass(self):
        import ast
        src=(ROOT/"ci/arm64-vm-smoke.py").read_text()
        ast.parse(src)
        self.assertIn('qemu-system-aarch64',src)
        self.assertIn('ARM64_GDM_INITIAL_SETUP_OK',src)
        self.assertIn('virtio-gpu-pci',src)
        self.assertIn('virtio-net-pci,netdev=net0,romfile=',src)
        self.assertNotIn('"-kernel"',src)
        self.assertNotIn('"-initrd"',src)
if __name__=="__main__": unittest.main()
