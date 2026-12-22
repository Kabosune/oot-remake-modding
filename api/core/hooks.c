// KaeGae hook points: the module's side. See hookpoints.S for the patch to main.
//
// A hook point is a place in main's code, named in the symbol pack, where Core's patch jumps to
// a stub. The stub calls the function pointer in the hook point's slot, when there is one. Core
// fills the slot only after checking that the place holds its own stub.
//
// main's code is marked execute-only, and where a console enforces that Core can't look. The patch
// therefore also writes a marker into the padding after main's read-only data: a hash of these very
// stubs, which the module is built with too. Without that marker the hook points stay off: the patch
// isn't there, or it is another Core's, whose stubs may hand over their arguments differently. With
// it they are on but not checked: another mod may still have patched the same place. If that is an
// older Core's patch, its stubs read other slots than these, which stay empty.
#include "core.h"

#define TAG 0x33304B4F4F48504BULL   // "KPHOOK03", just before each stub

void kp_view_entry(void);   // view_entry.S

bool kp_hooks_checked;
static bool marked;         // the marker of this Core's own patch is in main

static bool same_text(const char *a, const char *b) {
    for (; *a == *b; a++, b++)
        if (!*a)
            return true;
    return false;
}

static void on_move(void *actor) {
    kp_fire_actor_move(actor);
    if (kp_wants_player_move()) {
        const KaePlayer *link = kae_player_of(actor);
        if (link)
            kp_fire_player_move(link);
    }
}

static bool find_marker(void) {
    uintptr_t at = kp_main + kp_build->hook_marker;
    return kp_build->hook_marker && kp_readable(at, sizeof kp_build->marker) &&
           __builtin_memcmp((const void *)at, kp_build->marker, sizeof kp_build->marker) == 0;
}

// Puts `fn` in the hook point's slot if main holds Core's own stub there, or, where main's code
// can't be read, if it holds the marker of Core's own patch. Logs why not.
static bool place(const char *name, void *fn) {
    const kp_hookpoint_t *point = 0;
    for (uint32_t i = 0; i < kp_build->hookpoint_count; i++)
        if (same_text(kp_build->hookpoints[i].name, name))
            point = &kp_build->hookpoints[i];
    if (!point || !kp_build->hook_slots) {
        kp_logf("hook point %s off: this build's symbol pack doesn't have it", name);
        return false;
    }
    uintptr_t site = kp_main + point->site;
    bool check = kp_readable(site, 4);
    if (check) {
        uint32_t word = *(const uint32_t *)site;
        if ((word & 0xFC000000) != 0x14000000) {   // a b instruction
            kp_logf("hook point %s off: main isn't patched there (Core's .ips is missing or older)", name);
            return false;
        }
        int32_t offset = (int32_t)(word << 6) >> 4;   // imm26 * 4, signed
        uintptr_t stub = site + offset;
        if (stub < kp_main + 8 || stub >= kp_main + kp_build->size || !kp_readable(stub - 8, 8) ||
            *(const uint64_t *)(stub - 8) != TAG) {
            kp_logf("hook point %s off: something else patches that place in main", name);
            return false;
        }
    } else if (!marked) {
        kp_logf("hook point %s off: main's code can't be read here, and this Core's .ips left no marker (missing, skipped or from another Core)", name);
        return false;
    }
    void **slots = (void **)(kp_main + kp_build->hook_slots);
    slots[point->slot] = fn;
    if (check) {
        kp_logf("hook point in place: %s", name);
    } else {
        kp_hooks_checked = false;
        kp_logf("hook point on, NOT CHECKED: %s (main's code can't be read here; this Core's .ips marker is there)", name);
    }
    return true;
}

bool kp_hooks_start(void) {
    if (!kp_build->hook_slots) {
        kp_log("hook points off: this build's symbol pack has none");
        return false;
    }
    marked = find_marker();
    kp_logf("marker of this Core's .ips at main+0x%x: %s", kp_build->hook_marker, marked ? "found" : "not found");
    kp_hooks_checked = true;      // until a hook point is on without a check
    if (kp_view_start() && place("Camera.View", (void *)kp_view_entry))
        kp_event_on[KP_EV_VIEW] = true;
    if (kp_pouch_start() && place("Pouch.Equip", (void *)kp_pouch_entry))
        kp_event_on[KP_EV_POUCH_EQUIP] = true;
    bool move = place("Actor.MoveUpdate", (void *)on_move);
    kp_event_on[KP_EV_ACTOR_MOVE] = move;
    if (!move && !kp_event_on[KP_EV_VIEW] && !kp_event_on[KP_EV_POUCH_EQUIP])
        kp_hooks_checked = false;      // none is on
    return move;
}
