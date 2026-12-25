#!/usr/bin/env python3
"""Run the real JPEG decoder and image scaler on the host under ASan.

Uses minimal host substitutes for UEFI memory functions; no EFI SDK required.
The bundled wallpaper is decoded, checked against independently sampled RGB
values, resized at typical firmware resolutions, and decoded repeatedly.
"""
from pathlib import Path
import os
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
lib = root / "libeg"


def extract(path, signature):
    src = path.read_text()
    start = src.index(signature)
    end = src.index("\n}", start) + 2
    return src[start:end]


code = r"""
#include <stdio.h>
#include <stdlib.h>
#include <stdint.h>
#include <string.h>
#include <assert.h>
typedef void VOID;
typedef uint8_t UINT8;
typedef uint64_t UINT64;
typedef uintptr_t UINTN;
typedef int BOOLEAN;
#define IN
#define TRUE 1
#define FALSE 0
#define EFIX64
#define FP_MULTIPLIER ((UINTN)65536)
#define LOG(...) ((void)0)
typedef struct { UINT8 b,g,r,a; } EG_PIXEL;
typedef struct { UINTN Width, Height; BOOLEAN HasAlpha; EG_PIXEL *PixelData; } EG_IMAGE;
static unsigned allocations;
static void *AllocatePool(size_t n) { void *p=malloc(n); if(p) ++allocations; return p; }
static void MyFreePool(void *p) { if(p) { assert(allocations); --allocations; free(p); } }
static void MyCopyMem(void *d,const void*s,size_t n) { memcpy(d,s,n); }
static void SetMem(void *p,size_t n,UINT8 c) { memset(p,c,n); }
static void *MyMemCpy(void *d,const void*s,size_t n) {return memcpy(d,s,n);}
"""
code += extract(lib / "lodepng_xtra.c", "VOID *MyMemSet(")
code += '\n#include "nanojpeg.c"\n#undef free\n#undef malloc\n#undef memset\n#undef memcpy\n'
for signature in ["VOID egFreeImage(", "EG_IMAGE * egCreateImage(", "EG_IMAGE * egCopyImage(",
                  "EG_IMAGE * egCropImage(", "EG_IMAGE * egScaleImage(", "EG_IMAGE * egScaleToCover("]:
    code += "\n" + extract(lib / "image.c", signature)
code += "\n" + extract(lib / "nanojpeg_xtra.c", "EG_IMAGE * egDecodeJPEG(")
code += r"""
static void pixel(EG_IMAGE *image, UINTN x, UINTN y, int r,int g,int b) {
    EG_PIXEL p=image->PixelData[y*image->Width+x];
    assert(abs(p.r-r)<=12 && abs(p.g-g)<=12 && abs(p.b-b)<=12);
}
int main(int argc, char **argv) {
    assert(argc==2);
    FILE *f=fopen(argv[1],"rb"); assert(f);
    fseek(f,0,SEEK_END); long n=ftell(f); rewind(f);
    UINT8 *bytes=malloc(n); assert(fread(bytes,1,n,f)==(size_t)n); fclose(f);
    const UINTN sizes[][2]={{800,600},{1024,768},{1920,1080},{1,1},{1,768}};
    for (int pass=0;pass<3;pass++) {
        EG_IMAGE *im=egDecodeJPEG(bytes,n,0,FALSE);
        assert(im && im->Width==1800 && im->Height==1012);
        pixel(im,0,0,1,9,32);
        pixel(im,900,506,1,83,141);
        pixel(im,1300,330,86,197,225);
        pixel(im,1799,1011,1,8,36);
        for (unsigned j=0;j<sizeof sizes/sizeof sizes[0];j++) {
            UINTN w=sizes[j][0],h=sizes[j][1];
            EG_IMAGE *out=egScaleImage(im,w,h);
            assert(out && out->Width==w && out->Height==h);
            pixel(out,0,0,1,9,32);
            if(w>1 && h>1) pixel(out,w-1,h-1,1,8,36);
            // Check each interpolated channel stays within the range of its
            // source neighbours; corrupted unsigned weights violate this.
            for(UINTN y=0;y<h;y++) for(UINTN x=0;x<w;x++) {
                UINTN sx=w>1?x*(im->Width-1)/(w-1):0;
                UINTN sy=h>1?y*(im->Height-1)/(h-1):0;
                UINTN sx2=sx+(sx<im->Width-1), sy2=sy+(sy<im->Height-1);
                EG_PIXEL p=out->PixelData[y*w+x];
                EG_PIXEL a=im->PixelData[sy*im->Width+sx];
                EG_PIXEL b=im->PixelData[sy*im->Width+sx2];
                EG_PIXEL c=im->PixelData[sy2*im->Width+sx];
                EG_PIXEL d=im->PixelData[sy2*im->Width+sx2];
                #define BETWEEN(ch) (p.ch>=a.ch || p.ch>=b.ch || p.ch>=c.ch || p.ch>=d.ch) && (p.ch<=a.ch || p.ch<=b.ch || p.ch<=c.ch || p.ch<=d.ch)
                assert(BETWEEN(r)); assert(BETWEEN(g)); assert(BETWEEN(b));
                #undef BETWEEN
            }
            egFreeImage(out);
        }
        EG_IMAGE *cover = egScaleToCover(im,1024,768);
        assert(cover && cover->Width == 1024 && cover->Height == 768);
        // 1800x1012 -> centred 1349x1012 source rectangle.
        assert(!memcmp(cover->PixelData, im->PixelData+225, sizeof(EG_PIXEL)));
        assert(!memcmp(cover->PixelData+1024*768-1, im->PixelData+1011*1800+1573, sizeof(EG_PIXEL)));
        egFreeImage(cover);
        cover = egScaleToCover(im,1800,900);
        assert(cover && !memcmp(cover->PixelData, im->PixelData+56*1800, sizeof(EG_PIXEL)));
        egFreeImage(cover);
        assert(!egScaleToCover(im,0,768) && !egScaleToCover(NULL,1,1));
        egFreeImage(im);
        assert(egDecodeJPEG(bytes,1,0,FALSE)==NULL);
        assert(allocations==0);
    }
    EG_IMAGE *single=egCreateImage(1,1,TRUE); assert(single);
    single->PixelData[0]=(EG_PIXEL){1,2,3,255};
    EG_IMAGE *wide=egScaleImage(single,100,100);
    assert(wide && wide->PixelData[9999].r==3 && wide->PixelData[9999].a==255);
    egFreeImage(wide); egFreeImage(single); free(bytes); assert(allocations==0);
    puts("PASS: actual wallpaper JPEG decode, pixel fidelity, repeated cleanup, scaling and centred crops");
}
"""
with tempfile.TemporaryDirectory(prefix="ploader-image-test-") as dirname:
    src = Path(dirname) / "test.c"
    exe = Path(dirname) / "test"
    src.write_text(code)
    subprocess.run([os.environ.get("CC", "cc"), "-std=c11", "-O1",
                    "-g", "-fsanitize=address", "-fno-omit-frame-pointer",
                    "-fno-pie", "-no-pie", "-I", str(lib), str(src),
                    "-o", str(exe)], check=True)
    subprocess.run([str(exe), str(root / "theme/bg/background.jpg")], check=True,
                   env={**os.environ, "ASAN_OPTIONS": "detect_leaks=0"})
