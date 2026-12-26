#!/usr/bin/env bash
# Generate the shared Ploader/Plymouth mark and GRUB's 720p still frame.
set -euo pipefail
cd "$(dirname "$0")/../theme"
mkdir -p splash
magick icons/os_arch.png -channel RGB -evaluate set 100% +channel -strip PNG32:splash/logo.png
magick -size 2x2 xc:white -strip PNG24:splash/fill.png
magick -size 2x2 xc:'#383838' -strip PNG24:splash/track.png
magick -size 1280x720 xc:black \( splash/logo.png -resize 108x108 \) \
    -geometry +586+327 -composite -fill '#383838' -draw 'rectangle 525,561 754,566' \
    -fill white -draw 'rectangle 525,561 552,566' -strip PNG24:splash/grub.png
