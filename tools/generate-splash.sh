#!/usr/bin/env bash
# Generate the shared Ploader/Plymouth mark and GRUB's 1080p still frame.
set -euo pipefail
cd "$(dirname "$0")/../theme"
mkdir -p splash
magick icons/os_arch.png -channel RGB -evaluate set 100% +channel -strip PNG32:splash/logo.png
magick -size 2x2 xc:white -strip PNG24:splash/fill.png
magick -size 2x2 xc:'#383838' -strip PNG24:splash/track.png
magick -size 1920x1080 xc:black \( splash/logo.png -resize 162x162 \) \
    -geometry +879+491 -composite -fill '#383838' -draw 'rectangle 788,842 1132,850' \
    -fill white -draw 'rectangle 788,842 830,850' -strip PNG24:splash/grub.png
