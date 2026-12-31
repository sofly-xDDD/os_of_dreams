#!/usr/bin/env python3
"""Boot the built Live ISO and install into an isolated QEMU scratch disk.

No physical or host device is attached. The only writable guest drive is a
new qcow2 with a unique serial. The real GUI must launch without assistance;
then the same installer backend is exercised with a synthetic test account.
"""
import argparse
import os
from pathlib import Path
import shlex
import subprocess
import tempfile
import uuid
import pexpect

def run(*args, **kw):
    return subprocess.run([str(x) for x in args],check=True,**kw)

def guest_command(child, command, timeout):
    key=uuid.uuid4().hex[:12]
    # The complete marker is not present in the echoed shell command.
    child.sendline(f"({command}); rc=$?; printf '\\n%s%s=%s\\n' '__OOD_' '{key}' \"$rc\"")
    child.expect(r"__OOD_"+key+r"=(\d+)",timeout=timeout)
    if child.match.group(1)!="0":
        raise RuntimeError(f"VM command failed (status {child.match.group(1)}): {command[:120]}")

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("iso",type=Path)
    parser.add_argument("log",type=Path)
    a=parser.parse_args()
    iso=a.iso.resolve(strict=True)
    a.log.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="dreams-vm-") as directory, a.log.open("w",encoding="utf-8") as log:
        tmp=Path(directory)
        # Extract the exact Live kernel and initramfs; the test doesn't claim to
        # verify the ISO's bootloader menu by using this direct boot method.
        kernel=tmp/"vmlinuz-linux"; initrd=tmp/"initramfs-linux.img"
        for name,path in (("vmlinuz-linux",kernel),("initramfs-linux.img",initrd)):
            run("xorriso","-osirrox","on","-indev",iso,"-extract",f"/arch/boot/x86_64/{name}",path)
        disk=tmp/"blank-test-disk.qcow2"
        run("qemu-img","create","-f","qcow2",disk,"48G")
        kvm=os.access("/dev/kvm",os.R_OK|os.W_OK)
        code=Path("/usr/share/OVMF/OVMF_CODE_4M.fd")
        vars_template=Path("/usr/share/OVMF/OVMF_VARS_4M.fd")
        vars_file=tmp/"OVMF_VARS.fd"
        run("cp",vars_template,vars_file)
        serial="OOD-CI-DISK"
        args=["-machine","q35","-accel","kvm" if kvm else "tcg","-cpu","host" if kvm else "max",
              "-smp","4" if kvm else "2","-m","4096","-display","none","-vga","virtio","-serial","stdio","-monitor","none",
              "-no-reboot","-drive",f"if=pflash,format=raw,readonly=on,file={code}",
              "-drive",f"if=pflash,format=raw,file={vars_file}",
              "-drive",f"file={disk},format=qcow2,if=none,id=ci_disk",
              "-device",f"virtio-blk-pci,drive=ci_disk,serial={serial}","-cdrom",str(iso),
              "-netdev","user,id=net0","-device","virtio-net-pci,netdev=net0",
              "-kernel",str(kernel),"-initrd",str(initrd),
              "-append","archisobasedir=arch archisolabel=OS_OF_DREAMS console=tty0 console=ttyS0,115200n8"]
        child=pexpect.spawn("qemu-system-x86_64",args,encoding="utf-8",codec_errors="replace",timeout=420)
        child.logfile_read=log
        try:
            result=child.expect([r"archiso login:",r"root@archiso[^\r\n]*[#$]",r"archiso[^\r\n]*#"],timeout=420)
            if result==0:
                child.sendline("root")
                state=child.expect([r"Password:",r"root@archiso[^\r\n]*[#$]",r"archiso[^\r\n]*#"],timeout=30)
                if state==0:
                    child.sendline("")
                    child.expect([r"root@archiso[^\r\n]*[#$]",r"archiso[^\r\n]*#"],timeout=30)
            guest_command(child,"for i in $(seq 1 90); do if pgrep -u dreamer -x gnome-shell >/dev/null && pgrep -u dreamer -f '[o]od-install-live --autostart' >/dev/null; then echo GNOME_GUI_INSTALLER_AUTOSTART_OK; exit 0; fi; sleep 2; done; journalctl -b -u gdm --no-pager -n 40; exit 1",230)
            # Guard again inside the VM: only the freshly created, named disk
            # may be erased. The real installer revalidates identity/confirmation.
            payload=(
              "import json,runpy; m=runpy.run_path('/usr/bin/ood-install-live'); "
              "c=[d for d in m['disks']() if (d.get('serial') or '').strip()=='OOD-CI-DISK' and d['path']=='/dev/vda']; "
              "assert len(c)==1 and len(c[0].get('children',[]))==0; "
              "d=c[0]; print(json.dumps(dict(disk=m['disk_identity'](d),confirm=d['path'],erase=True,username='oodtester',hostname='dreams-vm-test',enc_password=m['hash_password']('TemporaryVMtest123!'),layout='us',filesystem='ext4',timezone='UTC')))"
            )
            guest_command(child,"set -o pipefail; /usr/bin/python -c "+shlex.quote(payload)+" | /usr/bin/ood-install-live --backend",2400)
            guest_command(child,"test -s /mnt/archinstall/boot/grub/grub.cfg && test -s /mnt/archinstall/etc/os-of-dreams/installed-profile && test -x /mnt/archinstall/usr/bin/bottles && ! grep -q '^dreamer:' /mnt/archinstall/etc/passwd && echo DISK_INSTALL_VERIFIED",40)
            print("Live GUI boot, automatic installer launch, and actual scratch-disk installation passed.")
        finally:
            child.close(force=True)

if __name__=="__main__":
    main()
