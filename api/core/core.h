// KaeGae Core: what Core's own source files share. Mods use ../include/kaegae.h instead.
#pragma once
#include <stdarg.h>
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#include "kae_svc.h"
#include "kaegae.h"

// The oldest minor version of this major version that Core still runs mods for (see kaegae.h).
// Raise it only when a change in the API really breaks the older mods.
#define KP_API_OLDEST_MINOR 5
#define KP_STR_(x) #x
#define KP_STR(x) KP_STR_(x)

// Hardware test switches (tools/kaemod.py --define NAME), off in normal builds:
//   KAE_NO_DEBUG_OUT  the log writes nothing (no svcOutputDebugString)
//   KAE_LOAD_ONLY     the module's start returns at once: Core and its mods do nothing

// ---- log (svcOutputDebugString; shows up in an emulator's log) ----
void kp_log(const char *text);
void kp_logf(const char *format, ...) __attribute__((format(printf, 1, 2)));
void kp_log_hex(const char *text, uint64_t value);                  // "text 0x1234"
void kp_log_2(const char *text, int64_t a, int64_t b);              // "text 12 34"
// Writes at most cap - 1 characters and a 0; returns the length written.
size_t kp_vformat(char *out, size_t cap, const char *format, va_list args);

// ---- the system (platform.c; the tests swap in their own) ----
void kp_debug_out(const char *text, size_t length);
bool kp_readable(uintptr_t address, size_t size);   // mapped and readable
bool kp_writable(uintptr_t address, size_t size);   // mapped, readable and writable

// ---- locks (two threads call into Core: the game's and its render thread) ----
typedef volatile char kp_lock_t;
// Spins a little, then sleeps between tries. Never only spin: the game runs threads of different
// priorities on the same core, and a thread that spins forever never lets a lower-priority thread
// that holds the lock run again (the game hangs, it doesn't crash).
static inline void kp_sleep_ns(int64_t ns) {
#if defined(__aarch64__)
    register int64_t x0 __asm__("x0") = ns;
    __asm__ volatile("svc #0xB" : "+r"(x0) : : "x1", "x2", "x3", "x4", "x5", "x6", "x7", KAE_SVC_CHANGES);
#else
    (void)ns;   // the PC unit tests: one thread, the lock is never contended
#endif
}
static inline void kp_lock(kp_lock_t *l) {
    for (int tries = 0; __atomic_test_and_set(l, __ATOMIC_ACQUIRE); tries++)
        if (tries >= 64)
            kp_sleep_ns(1000);
}
static inline void kp_unlock(kp_lock_t *l) { __atomic_clear(l, __ATOMIC_RELEASE); }

// The system's tick (svcGetSystemTick): 19.2 MHz on the Switch. 0 in the PC unit tests.
static inline uint64_t kp_tick(void) {
#if defined(__aarch64__)
    register uint64_t x0 __asm__("x0");
    __asm__ volatile("svc #0x1E" : "=r"(x0) : : "x1", "x2", "x3", "x4", "x5", "x6", "x7", KAE_SVC_CHANGES);
    return x0;
#else
    return 0;
#endif
}
#define KP_TICKS_PER_MS 19200

// Longshot (native PC static recomp) answers svcGetInfo(RandomEntropy) with a fixed deterministic
// pair and stubs sm: IPC (so non-HLE nn::fs calls like MountSdCardForDebug abort inside sdk).
static inline bool kp_is_longshot(void) {
#if defined(__aarch64__)
    uint64_t v[2];
    for (uint64_t i = 0; i < 2; i++) {
        register uint64_t x0 __asm__("x0");
        register uint64_t x1 __asm__("x1") = 11;   // RandomEntropy
        register uint64_t x2 __asm__("x2") = 0;
        register uint64_t x3 __asm__("x3") = i;
        __asm__ volatile("svc #0x29" : "=r"(x0), "+r"(x1), "+r"(x2), "+r"(x3) : : "x4", "x5", "x6", "x7", KAE_SVC_CHANGES);
        if ((uint32_t)x0 != 0)
            return false;
        v[i] = x1;
    }
    return v[0] == 0x5A3C9E1F0B7D2468ULL && v[1] == (0x5A3C9E1F0B7D2468ULL ^ 0x9E3779B97F4A7C15ULL);
#else
    return false;
#endif
}

// ---- the game: one entry per symbol pack (generated, see tools/kaegae_symbols.py) ----
typedef struct { const char *name; uint32_t offset; } kp_sym_t;
typedef struct { const char *name; uint32_t site; uint32_t slot; uint32_t menu_lo, menu_hi; } kp_hookpoint_t;   // menu: (0.9) the pause menu's code, for Pouch.Equip; 0..0 if none
typedef struct {
    const char *version;     // "1.1.1"
    const char *build_id;    // 40 hex digits
    uint32_t nnmain;         // module offset of nnMain
    uint32_t mod0;           // module offset of MOD0
    uint32_t size;           // mapped size of main
    uint32_t hook_slots;     // module offset of the hook slots (function pointers)
    const kp_sym_t *syms;    // sorted by name
    uint32_t sym_count;
    const kp_sym_t *fields;  // sorted by name
    uint32_t field_count;
    const kp_hookpoint_t *hookpoints;
    uint32_t hookpoint_count;
    uint32_t hook_marker;    // module offset of the marker Core's patch writes into main's read-only data; 0 if none
    uint8_t marker[16];      // what this Core's own patch writes there (tools/kaemod.py, hook_marker)
} kp_build_t;

extern const kp_build_t kp_builds[];
extern const unsigned kp_build_count;

extern uintptr_t kp_main;            // main's base address, 0 if the build isn't known
extern const kp_build_t *kp_build;

// The address of the GOT slot through which main calls the import `name`, or 0.
uintptr_t *kp_import_slot(const char *name);
// Puts `wrapper` in main's slot for the import `name`. Returns the function to call instead:
// whatever another module had put there, or `own`, Core's own import of the same function.
// Null, and nothing changed, if main doesn't import it, there would be nothing to call, or the slot
// can't be written.
void *kp_wrap_import(const char *name, void *wrapper, void *own);

// ---- mods ----
// Starts every registered mod, once; later calls do nothing. Every entry from the game calls it.
void kp_mods_ready(void);
// The mod whose start function is running, or null.
KaeMod *kp_mod_starting(void);

// ---- events ----
enum { KP_EV_FRAME, KP_EV_INPUT, KP_EV_DRAW, KP_EV_ACTOR_MOVE, KP_EV_PLAYER_MOVE, KP_EV_VIEW, KP_EV_POUCH_EQUIP, KP_EV_COUNT };
extern bool kp_hooks_checked;            // every hook point that is on was checked in main's code (hooks.c)
extern bool kp_event_on[KP_EV_COUNT];   // set by the service that feeds the event

void kp_fire_frame(void);
void kp_fire_input(KaeInput *seen, const KaeInput *real);
void kp_fire_draw(const KaeFrame *frame);
void kp_fire_actor_move(void *actor);
bool kp_wants_player_move(void);                 // someone subscribed: worth looking for Link
void kp_fire_player_move(const KaePlayer *link);
void kp_fire_view(KaeView *view);
int kp_fire_pouch_equip(KaePouchEquip *equip);   // 1 if a subscriber asked to skip the game's equip
bool kp_wants_pouch_equip(void);
void kp_unsubscribe_mod(const KaeMod *mod);

// ---- the Mods menu (menu.c) ----
void kp_menu_start(void);                                   // after the other services
void kp_menu_add_mod(const KaeMod *mod, const char *status); // status: null, or why the mod is off
bool kp_mod_off(const KaeMod *mod);                         // switched off in the menu: gets no events
bool kp_menu_on(void);
void kp_menu_frame(void);
// Before the mods' input functions. `real` is the copy the mods are handed: keys held for older
// mods' bindings are added to it and to `seen`, and taken out of `seen` again by kp_menu_input_done.
void kp_menu_input(KaeInput *seen, KaeInput *real);
void kp_menu_input_done(KaeInput *seen);                    // after the mods' input functions
void kp_menu_draw(int width, int height);

// ---- services, each started once from kp_module_init; false = off in this game ----
bool kp_draw_start(void);
bool kp_motion_start(void);
bool kp_input_start(void);
// The buttons held on player 1 and the handheld right now, read from the system (not from the
// game's last read). At most once a millisecond; null functions give 0.
uint64_t kp_input_live(void);
// ---- the keyboard (keyboard.c) ----
bool kp_keyboard_present(void);              // the system has the functions
bool kp_keyboard_on(void);                   // ... and the About tab's switch is on
void kp_keyboard_switch(bool on);
bool kp_keyboard_read(uint64_t keys[4]);     // keys held now, bit n = USB HID usage n; false if off
bool kp_hooks_start(void);
bool kp_pouch_start(void);                       // (0.9) the pouch functions (pouch.c), from kp_hooks_start
int  kp_pouch_entry(void *pouch, void *name, int mode, int flag, uintptr_t lr);   // Pouch.Equip's module side
bool kp_view_start(void);                        // the view event's symbols (view.c), from kp_hooks_start
bool kp_view_fov(void);                          // the view's field of view can be changed
bool kp_player_start(void);                      // after kp_hooks_start
extern bool kp_player_on;
extern bool kp_motion_on;

// Mods linked into Core's own module (bundle builds); empty otherwise.
extern KaeMod *__kae_mods_start[], *__kae_mods_end[];
