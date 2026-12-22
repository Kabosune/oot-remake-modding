// Module start: find main, start the services, take in the mods linked into this module.
#include "core.h"

extern void nnMain(void);   // exported by main

uintptr_t kp_main;
const kp_build_t *kp_build;

// Writes main's build ID as 40 hex digits, from the note its MOD0 header points at (the last two of
// its thirteen words). Empty if the header has no such note.
static void main_build_id(uintptr_t mod0, char out[41]) {
    out[0] = 0;
    if (!kp_readable(mod0, 13 * 4))
        return;
    uintptr_t note = mod0 + *(const int32_t *)(mod0 + 0x2C), end = mod0 + *(const int32_t *)(mod0 + 0x30);
    if (end - note != 0x24 || (note & 3) || !kp_readable(note, 0x24))
        return;
    // the sizes, the type, "GNU". Word by word: a constant with these 16 bytes would look like Core's own
    // note to tools/mknso.py.
    const uint32_t *word = (const uint32_t *)note;
    if (word[0] != 4 || word[1] != 20 || word[2] != 3 || word[3] != 0x00554E47)
        return;
    for (int i = 0; i < 20; i++) {
        uint8_t b = ((const uint8_t *)note)[16 + i];
        out[2 * i] = "0123456789ABCDEF"[b >> 4];
        out[2 * i + 1] = "0123456789ABCDEF"[b & 15];
    }
    out[40] = 0;
}

void kp_module_init(void) {
#ifdef KAE_LOAD_ONLY
    return;   // hardware test build: the module is loaded and does nothing at all
#endif
    uintptr_t nnmain = (uintptr_t)&nnMain;
    char id[41] = "";
    for (unsigned i = 0; i < kp_build_count; i++) {
        uintptr_t base = nnmain - kp_builds[i].nnmain;
        uintptr_t mod0 = base + kp_builds[i].mod0;
        // nnMain's offset gives a page-aligned base only for the right build; then check that MOD0 is
        // where that build has it. Not through the word at base + 4: that is in main's code, which is
        // marked execute-only, and reading it is an error where that is enforced.
        // An update can keep both places, so main's own build ID has to be the pack's, all of it.
        if ((base & 0xFFF) == 0 && kp_readable(mod0, 4) && *(const uint32_t *)mod0 == 0x30444F4D) {
            main_build_id(mod0, id);
            if (__builtin_memcmp(id, kp_builds[i].build_id, 41) != 0) {
                kp_logf("main looks like %s, but its build ID is %s", kp_builds[i].version, id[0] ? id : "missing");
                continue;
            }
            kp_main = base;
            kp_build = &kp_builds[i];
            break;
        }
    }
    for (KaeMod **m = __kae_mods_start; m < __kae_mods_end; m++)
        kae_register(*m);
    if (!kp_main) {
        kp_logf("Core %d.%d.%d: unknown game build, doing nothing. nnMain at %p", KAE_API_MAJOR, KAE_API_MINOR, KAE_CORE_PATCH,
                (void *)nnmain);
        kp_mods_ready();   // nothing will run: say so for each mod, now and as they register
        return;
    }
    kp_logf("Core %d.%d.%d loaded, game %s, main at %p", KAE_API_MAJOR, KAE_API_MINOR, KAE_CORE_PATCH, kp_build->version,
            (void *)kp_main);
    if (!kp_draw_start())
        kp_log("drawing off: main's nvnBootstrapLoader import wasn't found or can't be changed");
    if (!kp_input_start())
        kp_log("input off: main's GetNpadStates imports weren't found or can't be changed");
    if (!kp_motion_start())
        kp_log("motion off: main's GetSixAxisSensorStates import wasn't found or can't be changed");
    if (kp_hooks_start() && !kp_player_start())
        kp_log("player off: this build's symbol pack doesn't say where Link is");
    kp_menu_start();
}
