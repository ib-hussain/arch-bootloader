#!/usr/bin/env python3
"""Host regression test for wide and maximum mode selection with mocked GOP/UGA firmware.

Run with python3 tools/test-max-resolution.py; no EFI SDK is required. This
tests mode selection and fallback, not firmware ABI or actual screen output.
"""
from pathlib import Path
import os
import subprocess
import tempfile

source = (Path(__file__).resolve().parents[1] / "libeg/screen.c").read_text()
start = source.index("static UINT64 WidePriority(")
end = source.index("} // VOID egSetMaxResolution()", start) + 1

preamble = r"""
#include <assert.h>
#include <stdint.h>
#include <stdlib.h>
#include <stdio.h>

typedef void VOID;
typedef uint32_t UINT32;
typedef uint64_t UINT64;
typedef uintptr_t UINTN;
typedef int EFI_STATUS;
#define EFI_ERROR(s) ((s) != 0)
#define LOG(...) ((void)0)
#define refit_call2_wrapper(f, ...) (f)(__VA_ARGS__)
#define refit_call4_wrapper(f, ...) (f)(__VA_ARGS__)
#define refit_call5_wrapper(f, ...) (f)(__VA_ARGS__)

typedef struct {
    UINT32 HorizontalResolution, VerticalResolution;
} EFI_GRAPHICS_OUTPUT_MODE_INFORMATION;
typedef struct {
    UINT32 MaxMode, Mode;
    EFI_GRAPHICS_OUTPUT_MODE_INFORMATION *Info;
} GOP_MODE;
typedef struct GOP {
    GOP_MODE *Mode;
    EFI_STATUS (*QueryMode)(struct GOP *, UINT32, UINTN *,
                            EFI_GRAPHICS_OUTPUT_MODE_INFORMATION **);
    EFI_STATUS (*SetMode)(struct GOP *, UINT32);
} GOP;
typedef struct UGA {
    EFI_STATUS (*GetMode)(struct UGA *, UINT32 *, UINT32 *, UINT32 *, UINT32 *);
} UGA;

static GOP *GraphicsOutput;
static UGA *UgaDraw;
static UINTN egScreenWidth, egScreenHeight;
static struct { UINTN RequestedScreenWidth, RequestedScreenHeight; } GlobalConfig;
static EFI_GRAPHICS_OUTPUT_MODE_INFORMATION modes[] = {
    {800, 600}, {1920, 1080}, {2560, 1440}, {3840, 1080},
    {1280, 720}, {1600, 900}, {1366, 768}, {1024, 768}, {900, 506}, {1152, 648}
};
static unsigned set_calls, outstanding;
static unsigned rejected;
static int fail_set, fail_query, fail_uga;
static EFI_STATUS query(GOP *gop, UINT32 i, UINTN *size,
                        EFI_GRAPHICS_OUTPUT_MODE_INFORMATION **info) {
    (void)gop;
    if (fail_query || i == 3) return 1;
    *info = malloc(sizeof **info);
    assert(*info);
    **info = modes[i];
    *size = sizeof **info;
    ++outstanding;
    return 0;
}
static void FreePool(void *ptr) { assert(outstanding); --outstanding; free(ptr); }
static EFI_STATUS set(GOP *gop, UINT32 i) {
    ++set_calls;
    if (fail_set || (rejected & (1U << i))) return 1;
    gop->Mode->Mode = i;
    gop->Mode->Info = &modes[i];
    return 0;
}
static EFI_STATUS get(UGA *uga, UINT32 *w, UINT32 *h, UINT32 *d, UINT32 *r) {
    (void)uga;
    if (fail_uga) return 1;
    *w = 1024; *h = 768; *d = 32; *r = 60; return 0;
}
"""
tests = r"""
static void check(UINTN w, UINTN h) {
    assert(GlobalConfig.RequestedScreenWidth == w);
    assert(GlobalConfig.RequestedScreenHeight == h);
    if (w != 0) assert(egScreenWidth == w && egScreenHeight == h);
    assert(outstanding == 0);
}

int main(void) {
    GOP_MODE mode = {4, 0, &modes[0]};
    GOP gop = {&mode, query, set};
    UGA uga = {get};
    GraphicsOutput = &gop;

    egSetMaxResolution(); check(2560, 1440);
    assert(set_calls == 1);

    egSetMaxResolution(); check(2560, 1440);
    assert(set_calls == 1); // already in maximum mode

    mode.Mode = 0; mode.Info = &modes[0]; fail_set = 1;
    egSetMaxResolution(); check(800, 600);
    assert(set_calls == 2); // rejected maximum retains the active mode

    fail_query = 1; fail_set = 0;
    egSetMaxResolution(); check(800, 600);
    assert(set_calls == 2); // failed enumeration retains the active mode

    GraphicsOutput = NULL; UgaDraw = &uga;
    egSetMaxResolution(); check(1024, 768);

    fail_uga = 1;
    egSetMaxResolution(); check(0, 0);

    UgaDraw = NULL;
    egSetMaxResolution(); check(0, 0); // text-only firmware

    egSetWideResolution(); // text-only firmware
    UgaDraw = &uga;
    egSetWideResolution(); // no GOP
    assert(set_calls == 2);

    GraphicsOutput = &gop;
    mode.MaxMode = 10;
    fail_query = 0;
    mode.Mode = 1; mode.Info = &modes[1]; // firmware starts at 1080p
    egSetWideResolution();
    assert(mode.Mode == 4 && set_calls == 3); // 1280x720
    egSetWideResolution();
    assert(set_calls == 3);

    rejected = 1U << 4;
    mode.Mode = 2; mode.Info = &modes[2];
    egSetWideResolution();
    assert(mode.Mode == 9 && set_calls == 5); // 1152x648
    mode.Mode = 1; mode.Info = &modes[1];
    rejected |= 1U << 9;
    egSetWideResolution();
    assert(mode.Mode == 8 && set_calls == 8); // 900x506 over 800x600
    mode.MaxMode = 8;
    egSetWideResolution();
    assert(mode.Mode == 0 && set_calls == 10); // 800x600 over 1024x768

    mode.Mode = 7; mode.Info = &modes[7];
    fail_set = 1;
    egSetWideResolution();
    assert(mode.Mode == 7 && set_calls == 12 && outstanding == 0);
    fail_set = 0; fail_query = 1; set_calls = 0;
    egSetWideResolution();
    assert(mode.Mode == 7 && set_calls == 0);
    fail_query = 0; mode.MaxMode = 1;
    mode.Mode = 0; mode.Info = &modes[0];
    egSetWideResolution();
    assert(mode.Mode == 0 && set_calls == 0 && outstanding == 0);
    modes[0] = modes[1]; // no mode under the cap, retain current firmware mode
    egSetWideResolution();
    assert(mode.Mode == 0 && set_calls == 0 && outstanding == 0);
    assert(WidePriority(900,506) && WidePriority(800,600));
    assert(!WidePriority(1281,720) && !WidePriority(1280,721));
    assert(!WidePriority(1024,768) && !WidePriority(1920,1200));
    assert(!WidePriority(0,0) && !WidePriority(3840,1080));
    puts("PASS: GOP 720p limit, smaller modes, rejected modes, maximum and firmware fallback");
}
"""

with tempfile.TemporaryDirectory(prefix="ploader-gop-test-") as dirname:
    c_file = Path(dirname) / "test.c"
    executable = Path(dirname) / "test"
    c_file.write_text(preamble + "\n" + source[start:end] + "\n" + tests)
    subprocess.run(
        [os.environ.get("CC", "cc"), "-std=c11", "-Wall", "-Wextra", "-Werror",
         "-fsanitize=undefined", "-fno-sanitize-recover=all",
         str(c_file), "-o", str(executable)], check=True
    )
    subprocess.run([str(executable)], check=True)
