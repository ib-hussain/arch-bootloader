# Arch Rice Bootloader

Arch Rice Bootloader is Ibrahim Hussain's graphical UEFI boot manager for
[`archRicePack`](https://github.com/ib-hussain/archRicePack). It is based on
pearOS Ploader and upstream [rEFInd](https://www.rodsbooks.com/refind/). The EFI
binary remains named `ploader_x64.efi`, while the firmware entry is shown as
**Arch Rice Bootloader**.

![Ploader running in a 1024×768 OVMF virtual machine with the managed configuration](docs/uefi-picker.png)

## Scope

- x86-64 UEFI systems only. Legacy BIOS installations continue to use GRUB.
- The standalone picker waits five seconds. The managed archRicePack configuration waits ten seconds.
- The Arch wallpaper, icons, selection art, boot chime, and bitmap font are
  installed together under `EFI/ploader/theme`.
- The installed `ploader.conf` can chainload GRUB for Arch while Ploader remains
  the visible firmware boot manager. `archRicePack` uses that arrangement so
  GRUB remains an independent recovery fallback.
- Secure Boot requires a signed binary or shim workflow; the repository build
  is not signed automatically.

The theme is intentionally fixed in the binary. Configuration can still control
boot scanning, timeout, menu visibility, resolution, background scaling, and
manual boot entries.

## Build and install on Arch Linux

```bash
sudo pacman -S --needed base-devel git gnu-efi dosfstools efibootmgr
git clone https://github.com/ib-hussain/arch-bootloader.git
cd arch-bootloader
makepkg -si
sudo ploader-install --yes
```

The `archRicePack` UEFI installer performs these steps automatically from a
pinned commit. It installs GRUB first as the hidden Arch chainloader/fallback,
then installs Ploader and places its NVRAM entry first.

For a reproducible package build, set the exact source commit:

```bash
ARCH_RICE_BOOTLOADER_COMMIT=<full-commit-id> makepkg -Ccf
```

## Theme assets

Ploader loads these runtime paths relative to its EFI directory:

```text
theme/bg/background.jpg
theme/font.png
theme/icons/
bootsound.wav
```

`theme/font.png` is a 96-cell ASCII bitmap atlas generated from Inter Regular,
which is distributed under the SIL Open Font License. Regenerate it with:

```bash
python tools/generate-font-atlas.py \
  /path/to/Inter-Regular.ttf theme/font.png
```

WOFF/TTF fonts cannot be loaded by the EFI renderer. It accepts a transparent
PNG atlas containing characters 32–126 plus one fallback glyph.

## Boot behavior

The normal default is the interactive picker. `silent_menu true` can be set in
`ploader.conf` to boot the first detected entry without displaying the picker;
holding `Alt+M` requests the menu in that optional mode.

The `archRicePack` configuration uses a manual **Arch Linux** entry that launches
`\EFI\ArchLinux\grubx64.efi`. Automatic scanning remains available for Windows,
external drives, and optical media, while duplicate Arch kernel/GRUB entries are
excluded.

### Diagnosing an invisible picker

From Linux, inspect `sudo efibootmgr -v`. If `BootCurrent` is the Ploader
entry, GRUB appearing on screen does not by itself mean firmware skipped
Ploader: the Arch entry intentionally chainloads GRUB. The on-disk
`EFI/ploader/vars/PreviousBoot` file can provide additional evidence when
`use_nvram false` is configured.

Back up the installed `EFI/ploader/ploader.conf` on the mounted ESP. For a
diagnostic boot, disable silent mode, set `timeout 20`, set
`log_level 2` and leave the `resolution` directive absent so that the
firmware's active graphics mode is retained. After boot, the UTF-16LE
`EFI/ploader/ploader.log` (or `ploader.log` at the ESP root) records
the active display resolution, menu path, and launched entry.
Restore the normal five-second timeout and disable debugging after testing.
Keep the separate GRUB firmware entry available for recovery.

The maximum-resolution mode selection and fallback logic can be tested on a
regular Linux host using:

```bash
python3 tools/test-max-resolution.py
python3 tools/test-image-renderer.py
```

The first test checks the C implementation against mocked GOP and UGA
protocols; the second decodes the actual theme JPEG under AddressSanitizer,
checks pixel values, repeated cleanup and scaling at common resolutions.
The host tests substitute memory services, so they cannot catch a mismatch
between GNU-EFI and the firmware calling convention.

To test the actual x64 EFI application, build it with `make`. Install QEMU
for x86, OVMF, mtools, GRUB with x86_64-efi modules, and Python Pillow.
Set the two paths to a matching pair of non-Secure-Boot
firmware images on your system. For example, on Debian with 4 MiB OVMF:

```bash
OVMF_CODE=/usr/share/OVMF/OVMF_CODE_4M.fd OVMF_VARS=/usr/share/OVMF/OVMF_VARS_4M.fd python3 tools/test-uefi-picker.py
```

The test uses a temporary FAT image and a private copy of the firmware
variables. It compares the rendered wallpaper with the bundled JPEG,
checks the automatic timeout, and requires a serial message from a
test GRUB image. It stops there without booting an OS.

## Credits and licences

The boot manager code retains the licences and copyright notices inherited from
rEFInd and Ploader. See `COPYING.txt`, `LICENSE.txt`, `CREDITS.txt`, and
`README.txt`. The generated Inter font atlas is covered by
`theme/LICENSE.Inter.txt`.
