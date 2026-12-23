/*
 * libeg/nanojpeg_xtra.c
 * JPEG image handling functions -- rEFInd interface for NanoJPEG
 *
 * copyright (c) 2018 by by Roderick W. Smith, and distributed
 * under the terms of the GNU GPL v3, or (at your option) any
 * later version.
 *
 * See https://keyj.emphy.de/nanojpeg/ for the original NanoJPEG.
 *
 */
/*
 * This program is free software: you can redistribute it and/or modify
 * it under the terms of the GNU General Public License as published by
 * the Free Software Foundation, either version 3 of the License, or
 * (at your option) any later version.
 *
 * This program is distributed in the hope that it will be useful,
 * but WITHOUT ANY WARRANTY; without even the implied warranty of
 * MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
 * GNU General Public License for more details.
 *
 * You should have received a copy of the GNU General Public License
 * along with this program.  If not, see <http://www.gnu.org/licenses/>.
 */

#include "global.h"
#include "../ploader/screen.h"
#include "../ploader/lib.h"
// nanojpeg.c is weird; it doubles as both a header file and a .c file,
// depending on whether _NJ_INCLUDE_HEADER_ONLY is defined....
#define _NJ_INCLUDE_HEADER_ONLY
#include "nanojpeg.c"

// Decode JPEG data into something libeg can use. This function is a wrapper around
// various NanoJPEG functions.
EG_IMAGE * egDecodeJPEG(IN UINT8 *FileData, IN UINTN FileDataLength, IN UINTN IconSize, IN BOOLEAN WantAlpha) {
    EG_IMAGE *NewImage = NULL;
    unsigned Width, Height;
    UINT8 *JpegData;
    BOOLEAN IsColor;
    UINTN i;
    nj_result_t Result;

    (void) IconSize;
    Result = njDecode((VOID *) FileData, FileDataLength);
    if (Result != NJ_OK)
        goto cleanup;

    Width = njGetWidth();
    Height = njGetHeight();

    // allocate image structure and buffer
    NewImage = egCreateImage(Width, Height, WantAlpha);
    if (NewImage == NULL)
        goto cleanup;

    JpegData = njGetImage();
    IsColor = njIsColor();

    // Annoyingly, EFI and NanoJPEG use different ordering of RGB values in
    // their pixel data representations, so we've got to adjust them....
    for (i = 0; i < (NewImage->Height * NewImage->Width); i++) {
        NewImage->PixelData[i].r = IsColor ? JpegData[i * 3] : JpegData[i];
        NewImage->PixelData[i].g = IsColor ? JpegData[i * 3 + 1] : JpegData[i];
        NewImage->PixelData[i].b = IsColor ? JpegData[i * 3 + 2] : JpegData[i];
        NewImage->PixelData[i].a = WantAlpha ? 255 : 0;
    }
cleanup:
    // njGetImage returns a borrowed buffer; njDone owns and frees it.
    njDone();
    return NewImage;
} // EG_IMAGE * egDecodeJPEG()
