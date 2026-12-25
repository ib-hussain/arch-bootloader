#!/usr/bin/env python3
"""Boot the built x64 picker and a test GRUB in a disposable OVMF VM."""
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import tempfile
import time

from PIL import Image, ImageChops, ImageStat

root = Path(__file__).resolve().parents[1]
code = Path(os.environ["OVMF_CODE"]).resolve()
variables = Path(os.environ["OVMF_VARS"]).resolve()
grub_dir = os.environ.get("GRUB_EFI_DIR", "/usr/lib/grub/x86_64-efi")
source = Image.open(root / "theme/bg/background.jpg").convert("RGB")


def command(vm, name, **args):
    vm.stdin.write(json.dumps({"execute": name, "arguments": args}) + "\n")
    vm.stdin.flush()
    while True:
        reply = json.loads(vm.stdout.readline())
        if "error" in reply:
            raise RuntimeError(reply)
        if "return" in reply:
            return


with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp)
    boot = work / "EFI/BOOT"
    arch = work / "EFI/ArchLinux"
    boot.mkdir(parents=True)
    arch.mkdir()
    shutil.copy(root / "ploader/ploader_x64.efi", boot / "BOOTX64.EFI")
    shutil.copytree(root / "theme", boot / "theme")
    (boot / "ploader.conf").write_text(r"""timeout 5
log_level 2
use_nvram false
resolution 1024 768
scanfor manual
menuentry "Arch Linux" {
    icon \EFI\BOOT\theme\icons\os_arch.png
    loader \EFI\ArchLinux\grubx64.efi
    graphics on
}
""")
    # Print to a separate serial port to prove that GRUB actually ran.
    (work / "test.cfg").write_text("serial --unit=0\nterminal_output serial\necho PICKER_PASS\n")
    sp.run(["grub-mkimage", "-d", grub_dir, "-O", "x86_64-efi", "-p", "/EFI/ArchLinux",
            "-o", arch / "grubx64.efi", "-c", "test.cfg", "normal", "echo", "serial",
            "terminal", "fat"], cwd=work, check=True)
    sp.run(["mformat", "-C", "-i", "esp.img", "-T", "131072", "::"], cwd=work, check=True)
    sp.run(["mcopy", "-si", "esp.img", "EFI", "::/"], cwd=work, check=True)
    shutil.copy(variables, work / "vars.fd")
    args = ["qemu-system-x86_64", "-nodefaults", "-machine", "q35", "-m", "384",
            "-display", "none", "-vga", "std", "-qmp", "stdio", "-serial", "file:serial",
            "-drive", f"if=pflash,unit=0,readonly=on,format=raw,file={code}",
            "-drive", "if=pflash,unit=1,format=raw,file=vars.fd",
            "-drive", "file=esp.img,format=raw"]
    with sp.Popen(args, cwd=work, stdin=sp.PIPE, stdout=sp.PIPE, text=True) as vm:
        try:
            command(vm, "qmp_capabilities")
            deadline = time.monotonic() + 45
            seen = False
            while time.monotonic() < deadline:
                time.sleep(0.25)
                command(vm, "screendump", filename="frame.ppm")
                with Image.open(work / "frame.ppm") as frame:
                    if frame.size != (1024, 768):
                        continue
                    # The handoff must never fill the display with bright green.
                    r, g, b = frame.getpixel((0, 0))
                    assert not (g > 100 and r < 30 and b < 30), "green handoff"
                    if not seen:
                        # Exclude the centred controls, compare against an independent decoder.
                        ref = source.resize(frame.size)
                        diff = ImageChops.difference(frame, ref)
                        seen = all(max(ImageStat.Stat(diff.crop(box)).mean) < 6 for box in
                                   [(0, 0, 300, 768), (724, 0, 1024, 768)]) and (
                                   frame.getpixel((512, 360))[2] > 150 and
                                   frame.crop((350, 700, 675, 745)).getextrema()[0][1] > 210)
                if b"PICKER_PASS" in (work / "serial").read_bytes():
                    break
            else:
                raise RuntimeError("GRUB did not report a successful handoff")
            assert seen, "picker wallpaper or countdown did not match"
            command(vm, "quit")
            vm.wait(timeout=5)
        finally:
            if vm.poll() is None:
                vm.kill()
    log = sp.check_output(["mtype", "-i", "esp.img", "::/EFI/BOOT/ploader.log"],
                          cwd=work).decode("utf-16le")
    assert "Menu timeout expired" in log and "Launching 'grubx64.efi'" in log
    print("PASS: UEFI wallpaper, automatic countdown and GRUB serial confirmation")
