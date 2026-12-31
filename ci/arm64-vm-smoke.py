#!/usr/bin/env python3
"""Cold boot a disposable ARM disk; never attach host devices or skip EFI/GRUB."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

def main():
    p=argparse.ArgumentParser()
    p.add_argument("test_disk", type=Path)
    p.add_argument("log", type=Path)
    a=p.parse_args()
    disk=a.test_disk.resolve(strict=True)
    # Only the builder's newly created, test-instrumented regular file.
    rt=Path(os.environ["RUNNER_TEMP"]).resolve()
    assert disk.is_file() and disk.name == "disk.raw" and disk.parent.parent == rt and disk.parent.name.startswith("dreams-arm64.")
    assert os.environ.get("GITHUB_ACTIONS")=="true"
    firmware=Path("/usr/share/AAVMF/AAVMF_CODE.fd")
    var_template=Path("/usr/share/AAVMF/AAVMF_VARS.fd")
    assert firmware.is_file() and var_template.is_file()
    a.log.parent.mkdir(parents=True,exist_ok=True)
    kvm=os.access("/dev/kvm",os.R_OK|os.W_OK)
    with tempfile.TemporaryDirectory(prefix="dreams-arm64-vm-") as work:
        varsfile=Path(work)/"AAVMF_VARS.fd"
        shutil.copyfile(var_template,varsfile)
        cmd=["qemu-system-aarch64","-machine","virt,gic-version=3","-accel","kvm" if kvm else "tcg","-cpu","host" if kvm else "max",
             "-smp","4" if kvm else "2","-m","4096","-display","none","-monitor","none",
             "-serial",f"file:{a.log.resolve()}","-no-reboot",
             "-drive",f"if=pflash,format=raw,readonly=on,file={firmware}",
             "-drive",f"if=pflash,format=raw,file={varsfile}",
             "-drive",f"file={disk},format=raw,if=none,id=guestdisk",
             "-device","virtio-blk-pci,drive=guestdisk",
             "-device","virtio-gpu-pci","-device","qemu-xhci","-device","usb-kbd","-device","usb-tablet",
             "-device","virtio-rng-pci","-netdev","user,id=net0","-device","virtio-net-pci,netdev=net0,romfile=",
             "-snapshot"]
        print("Cold boot from GRUB/EFI, no -kernel, no -initrd, no ISO.", "KVM" if kvm else "TCG",flush=True)
        with (a.log.parent/"arm64-qemu-runtime.txt").open("w") as stderr:
            vm=subprocess.Popen(cmd,stdout=stderr,stderr=stderr)
            try:
                for _ in range(600):
                    if vm.poll() is not None:
                        stderr.flush()
                        details=(a.log.parent/"arm64-qemu-runtime.txt").read_text(errors="replace")
                        raise RuntimeError(f"QEMU exited early: {vm.returncode}: {details[-2000:]}")
                    log=a.log.read_text(errors="replace") if a.log.exists() else ""
                    if "ARM64_GDM_INITIAL_SETUP_OK" in log:
                        print("Verified native AArch64 cold boot from installed disk, GDM and GNOME initial setup.",flush=True)
                        return
                    if "Kernel panic - not syncing" in log:
                        raise RuntimeError("Kernel panic in ARM64 cold boot")
                    if "ARM64_GDM_INITIAL_SETUP_FAILED" in log:
                        raise RuntimeError("GNOME initial setup did not become ready")
                    time.sleep(2)
                raise TimeoutError("ARM64 VM failed to reach GNOME initial setup within 20 minutes")
            finally:
                vm.terminate()
                try: vm.wait(timeout=15)
                except subprocess.TimeoutExpired: vm.kill(); vm.wait()
                if a.log.exists(): print(a.log.read_text(errors="replace")[-14000:],flush=True)

if __name__=="__main__":
    main()
