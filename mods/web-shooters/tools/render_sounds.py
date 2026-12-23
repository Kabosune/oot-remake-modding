#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Writes Web Shooters' own sounds to .wav files, to listen to them without the game. The mod works the same samples out
while it runs (src/sound.c); no file here ships. Needs clang.

    python3 mods/web-shooters/tools/render_sounds.py <folder>
"""
import pathlib, subprocess, sys, tempfile, wave

MOD = pathlib.Path(__file__).resolve().parents[1]
EVENTS = {'put-on': 1, 'take-off': 2, 'shoot': 4, 'swing-start': 8, 'cannot-shoot': 16, 'let-go': 32, 'land': 64, 'hit': 128}
LOOPS = ['loop-rushing-down', 'loop-rushing-along', 'loop-rope', 'loop-speed', 'loop-lowest-point', 'loop-skid']
MAIN = r'''
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <stdbool.h>
#include <stdint.h>
void web_synth_event(uint32_t, float); void web_synth_loops(const float[6]); void web_synth_render(int16_t *, int, float);
void web_log(const char *f, ...) { (void)f; } void web_link_emit(const char *n, int k, void *h) { (void)n; (void)k; (void)h; }
bool web_link_can_emit(void) { return false; } bool web_link_loop_alive(const void *h) { (void)h; return false; }
void web_link_stop(void *h) { (void)h; } void web_link_handles_clear(void *h) { (void)h; }
#define STUB(r, n) r n(void) { return (r)0; }
STUB(int, _ZN2nn5audio29GetDefaultVirtualOutputDeviceEPNS0_15AudioDeviceNameE)
STUB(int, _ZN2nn5audio16OpenOutputStreamEPNS0_16OutputStreamTypeEPNS_2os11SystemEventEPvmRKNS0_15AudioDeviceNameERKNS0_12StreamFormatEii)
STUB(int, _ZN2nn5audio17StartOutputStreamEPNS0_16OutputStreamTypeE) STUB(int, _ZN2nn5audio17CloseOutputStreamEPNS0_16OutputStreamTypeE)
STUB(int, _ZN2nn5audio29GetOutputStreamFreeFrameCountEPKNS0_16OutputStreamTypeE) STUB(int, _ZN2nn5audio17WriteOutputStreamEPNS0_16OutputStreamTypeEPKvi)
#ifdef _WIN32
void *aligned_alloc(size_t a, size_t n) { (void)a; (void)n; return 0; }
#endif
static int16_t pcm[4800 * 2];
int main(int argc, char **argv) {       // <raw file> <event bits> <loop, -1: none>
    FILE *f = fopen(argv[1], "wb"); if (argc < 4 || !f) return 1;
    int loop = atoi(argv[3]);
    web_synth_event((uint32_t)atoi(argv[2]), 1);
    for (int i = 0; i < (loop < 0 ? 9 : 60); i++) {     // tenths of a second; a loop swells and fades
        float want[6] = { 0 }; if (loop >= 0) want[loop] = i < 25 ? (float)i / 25 : i < 50 ? (float)(50 - i) / 25 : 0;
        web_synth_loops(want); web_synth_render(pcm, 4800, 1); fwrite(pcm, 4, 4800, f);
    }
    return fclose(f);
}
'''


def main():
    if len(sys.argv) != 2 or sys.argv[1].startswith('-'):
        sys.exit(__doc__)
    out = pathlib.Path(sys.argv[1])
    if MOD.parents[1] in out.resolve().parents:
        sys.exit('pick a folder outside the repo')
    out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = pathlib.Path(tmp)
        (tmp / 'main.c').write_text(MAIN)
        exe = tmp / 'render.exe'
        subprocess.run(['clang', '-std=c11', '-O2', '-DKAE_BUILDING_CORE', '-D_CRT_SECURE_NO_WARNINGS', f'-I{MOD.parents[1] / "api/include"}',
                        str(tmp / 'main.c'), str(MOD / 'src/sound.c'), '-o', str(exe)], check=True)
        for name, bits, loop in [(n, b, -1) for n, b in EVENTS.items()] + [(n, 0, i) for i, n in enumerate(LOOPS)]:
            subprocess.run([str(exe), str(tmp / 'raw'), str(bits), str(loop)], check=True)
            with wave.open(str(out / f'{name}.wav'), 'wb') as w:
                w.setnchannels(2); w.setsampwidth(2); w.setframerate(48000)
                w.writeframes((tmp / 'raw').read_bytes())
            print(out / f'{name}.wav')


if __name__ == '__main__':
    main()
