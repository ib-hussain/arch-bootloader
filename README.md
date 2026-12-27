# Arch Rice Bootloader

Arch Rice Bootloader is Ibrahim Hussain's graphical UEFI boot manager for
[`archRicePack`](https://github.com/ib-hussain/archRicePack). It is based on
pearOS Ploader and upstream [rEFInd](https://www.rodsbooks.com/refind/). The EFI
binary remains named `ploader_x64.efi`, while the firmware entry is shown as
**Arch Rice Bootloader**.

![Ploader running in a 1280×720 OVMF virtual machine with the managed configuration](docs/uefi-picker.png)

## Scope

- x86-64 UEFI systems only. Legacy BIOS installations continue to use GRUB.
- The standalone picker waits five seconds. The managed archRicePack configuration waits ten seconds.
- The Arch wallpaper, icons, selection art, boot chime, and bitmap font are
  installed together under `EFI/ploader/theme`.
- The installed `ploader.conf` can chainload GRUB for Arch while Ploader remains
  the visible firmware boot manager. `archRicePack` uses that arrangement so
  GRUB remains an independent recovery fallback.
- Package version **1-2** includes the signed x64 release. Secure Boot also
  requires firmware trust and an independently verified downstream boot chain.

The theme is intentionally fixed in the binary. Configuration can still control
boot scanning, timeout, menu visibility, resolution, background scaling, and
manual boot entries.

## Arch startup screen

Selecting the graphical `\EFI\ArchLinux\grubx64.efi` entry, by keyboard
or timeout, draws the white Arch mark and the first eighth of a progress bar
on black. This adds no delay. Other EFI paths retain their normal handoff.
If the logo is missing, Ploader continues booting on black.

![Ploader drawing the Arch splash in OVMF at 1280×720](docs/arch-splash.png)

The [archRicePack installer](https://github.com/ib-hussain/archRicePack/blob/main/installation/installation.md)
sets up the matching GRUB frame and Plymouth theme. Plymouth advances the
bar using its boot estimate. Installing Ploader alone changes only the EFI
stage. To regenerate the shared PNGs from the Arch picker icon, run
`tools/generate-splash.sh` with ImageMagick 7 installed.

## Release 1 signing

[Signed EFI application](release/1/ploader_x64.efi) · [Public DER certificate](release/1/ib-hussain.cer) · [PEM certificate](release/1/ib-hussain.pem)

The self-signed certificate identifies Ibrahim Hussain (ib-hussain). The
name is a label. GitHub and Microsoft have not authenticated this certificate.
The one-time release key was discarded after signing. Future release keys
need separate trust. For upgrades with a stable personal key, use the
archRicePack installer's `--sign-local` option starting with the first install.

Verify this release with sbsigntools from the repository root.

```bash
cd release/1
sha256sum -c SHA256SUMS
sbverify --cert ib-hussain.pem ploader_x64.efi
openssl x509 -in ib-hussain.pem -noout -fingerprint -sha256
```

DER certificate SHA-256 is `58f61893a81174668700a96566479728a11e822cb12920a688907269f9a4f3d6`.
Verify the fingerprint independently before considering firmware trust.
The package ships this exact signed image and keeps the unsigned build under
`/usr/share/arch-rice-bootloader/unsigned/` for owner signing. The signature
covers only Ploader. It does not cover GRUB, kernels, drivers or the pacman
archive. Keep Secure Boot off for the current managed GRUB setup. Never
clear firmware keys to install this release.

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
theme/splash/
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

### Display modes and scaling

The bundled sample and the managed configuration both use `resolution widescreen`.
Ploader selects **1280×720** when available. If the firmware lacks or
rejects it, Ploader tries smaller 16:9 modes, then other usable modes
within 1280×720. If all candidates fail, it leaves the existing firmware
mode alone, even if that mode is larger. The GRUB still frame is 1280×720.

Omit the directive to keep the firmware mode or use an explicit setting
such as `resolution 1920 1080` to opt into another supported resolution.

With `banner_scale fillscreen`, the original 1800×1012 JPEG is centre-cropped
to the screen aspect ratio before scaling. The [1024×768 example](docs/uefi-picker-4x3.png)
shows the resulting side crop. Icons, spacing and glyphs scale uniformly with
screen height relative to the 768-pixel layout, within limits for unusually
small or large displays.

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
Restore your original configuration after testing.
Keep the separate GRUB firmware entry available for recovery.

The widescreen and maximum-resolution mode selection logic can be tested on a
regular Linux host using:

```bash
python3 tools/test-max-resolution.py
python3 tools/test-image-renderer.py
```

The first test checks the C implementation against mocked GOP and UGA
protocols. The second decodes the actual theme JPEG under AddressSanitizer,
checks pixel values, and tests cleanup, scaling and centred crops.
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
checks the Arch splash log after automatic selection or `--enter`, and requires a serial message from a
test GRUB image. It stops there without booting an OS.

The default test expects automatic selection of 1280×720. Append
`--resolution 1024x768 --expect 1024x768` to exercise the 4:3 crop or
`--config ../archRicePack/configs/bootloader/ploader.conf` to test the managed
picker. Use `--screenshot picker.png --splash-screenshot splash.png` to
save both the picker and the Arch handoff frame.

## Credits and licences

The boot manager code retains the licences and copyright notices inherited from
rEFInd and Ploader. See `COPYING.txt`, `LICENSE.txt`, `CREDITS.txt`, and
`README.txt`. The generated Inter font atlas is covered by
`theme/LICENSE.Inter.txt`.

### Owner-signed Secure Boot

Package 1-2 retains the signed v1 release and updates the source build for
the optional [archRicePack Secure Boot workflow](https://github.com/ib-hussain/archRicePack/blob/main/installation/secure-boot.md).
The locally signed picker also draws the Arch splash for the dedicated
ArchRice shim entry. Use that workflow for the entire verified chain.
Installing the release EFI alone does not provision firmware trust.
