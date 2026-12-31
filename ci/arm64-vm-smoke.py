#!/usr/bin/env python3
"""Cold boot a disposable ARM disk; never attach host devices or skip EFI/GRUB."""
import argparse
import os
import json
import socket
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

def screenshot(socket_path, filename):
    # QEMU Monitor Protocol is confined to this private VM socket.
    try:
        with socket.socket(socket.AF_UNIX) as sock:
            sock.settimeout(8)
            sock.connect(str(socket_path))
            with sock.makefile("rwb") as stream:
                stream.readline()
                for request in (
                    {"execute":"qmp_capabilities"},
                    {"execute":"screendump","arguments":{"filename":str(filename)}},
                ):
                    stream.write((json.dumps(request)+"\n").encode())
                    stream.flush()
                    while True:
                        line=stream.readline()
                        if not line: return
                        response=json.loads(line)
                        if "error" in response:
                            print("Screenshot unavailable:",response["error"],flush=True)
                            return
                        if "return" in response: break
    except (OSError,ValueError) as e:
        print("Screenshot unavailable:",e,flush=True)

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
        qmp=Path(work)/"qmp.sock"
        # CI has no nested KVM. Avoid max's experimental ISA extensions and use
        # all four host vCPUs with MTTCG. Apple Silicon uses HVF, not this slow TCG.
        cpu_models=subprocess.run(["qemu-system-aarch64","-cpu","help"],capture_output=True,text=True,check=True).stdout
        cpu="host" if kvm else ("neoverse-n1" if "neoverse-n1" in cpu_models else "max")
        cmd=["qemu-system-aarch64","-machine","virt,gic-version=3","-accel","kvm" if kvm else "tcg,thread=multi,tb-size=256","-cpu",cpu,
             "-smp","4","-m","4096","-display","none","-monitor","none",
             "-serial",f"file:{a.log.resolve()}","-qmp",f"unix:{qmp},server=on,wait=off","-no-reboot",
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
                limit=900 if kvm else 3600
                for attempt in range(limit//2):
                    if attempt and attempt%150==0:
                        print("Waiting for GUI; host elapsed",attempt*2,"seconds",flush=True)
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
                raise TimeoutError(f"ARM64 VM failed to reach GNOME initial setup within {limit//60} minutes")
            finally:
                if vm.poll() is None:
                    screenshot(qmp,(a.log.parent/"arm64-screen.ppm").resolve())
                vm.terminate()
                try: vm.wait(timeout=15)
                except subprocess.TimeoutExpired: vm.kill(); vm.wait()
                if a.log.exists(): print(a.log.read_text(errors="replace")[-14000:],flush=True)

if __name__=="__main__":
    main()
