#!/usr/bin/env python3
"""Boot the built x64 picker and a test GRUB in a disposable OVMF VM."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess as sp
import tempfile
import time

from PIL import Image, ImageChops, ImageOps, ImageStat

parser = argparse.ArgumentParser()
parser.add_argument("--resolution", default="widescreen", help="widescreen or WIDTHxHEIGHT")
parser.add_argument("--expect", default="1280x720", help="expected GOP mode")
parser.add_argument("--screenshot", type=Path)
parser.add_argument("--splash-screenshot", type=Path, help="save the Arch handoff frame")
parser.add_argument("--config", type=Path, help="test an installed configuration instead of the fixture")
parser.add_argument("--enter", action="store_true", help="select Arch with Enter instead of waiting")
opts = parser.parse_args()
width, height = map(int, opts.expect.split("x"))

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
    config = r"""timeout 10
log_level 2
use_nvram false
resolution widescreen
scanfor manual
menuentry "Arch Linux" {
    icon \EFI\BOOT\theme\icons\os_arch.png
    loader \EFI\ArchLinux\grubx64.efi
    graphics on
}
"""
    if opts.config:
        config = opts.config.read_text() + "\nlog_level 2\n"
        shutil.copytree(root / "theme", work / "EFI/ploader/theme")
    else:
        config = config.replace("widescreen", opts.resolution.replace("x", " "))
    (boot / "ploader.conf").write_text(config)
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
            splash_seen = False
            while time.monotonic() < deadline:
                time.sleep(0.25)
                command(vm, "screendump", filename="frame.ppm")
                with Image.open(work / "frame.ppm") as frame:
                    if frame.size != (width, height):
                        continue
                    # The handoff must never fill the display with bright green.
                    r, g, b = frame.getpixel((0, 0))
                    assert not (g > 100 and r < 30 and b < 30), "green handoff"
                    if seen and opts.splash_screenshot and not splash_seen:
                        # Only capture the black handoff with both the logo and the bar.
                        x = (width - height * 32 // 100) // 2
                        y = height * 78 // 100 + 1
                        if (r == g == b == 0 and frame.getpixel((x + 2, y))[0] == 255
                                and frame.getpixel((width // 2, y))[0] == 56
                                and frame.getpixel((width // 2, height // 2))[0] > 200):
                            frame.save(opts.splash_screenshot)
                            splash_seen = True
                    if not seen:
                        # Exclude the centred controls, compare against an independent decoder.
                        ref = ImageOps.fit(source, frame.size)
                        diff = ImageChops.difference(frame, ref)
                        edges = [(0, 0, width // 4, height), (3 * width // 4, 0, width, height)]
                        tile = frame.crop((width // 2 - height // 16, height * 7 // 16,
                                           width // 2 + height // 16, height * 9 // 16))
                        timer = frame.crop((width // 4, height * 9 // 10, 3 * width // 4, height))
                        seen = (all(max(ImageStat.Stat(diff.crop(box)).mean) < 6 for box in edges)
                                and tile.getextrema()[0][1] > 150 and timer.getextrema()[0][1] > 210)
                        if seen and opts.screenshot:
                            frame.save(opts.screenshot)
                        if seen and opts.enter:
                            command(vm, "send-key", keys=[{"type": "qcode", "data": "ret"}])
                if b"PICKER_PASS" in (work / "serial").read_bytes():
                    break
            else:
                raise RuntimeError("GRUB did not report a successful handoff")
            assert seen, "picker wallpaper or countdown did not match"
            if opts.splash_screenshot:
                assert splash_seen, "Arch splash frame not captured"
            command(vm, "quit")
            vm.wait(timeout=5)
        finally:
            if vm.poll() is None:
                vm.kill()
    log = sp.check_output(["mtype", "-i", "esp.img", "::/EFI/BOOT/ploader.log"],
                          cwd=work).decode("utf-16le")
    assert ("Menu timeout expired" in log) != opts.enter
    assert "Arch splash ready" in log and "Launching 'grubx64.efi'" in log, log
    assert f"Active display resolution: {width}x{height}" in log, log
    print(f"PASS: {width}x{height} UEFI wallpaper, Arch splash and GRUB serial confirmation")
