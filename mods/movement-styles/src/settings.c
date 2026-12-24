// SPDX-License-Identifier: GPL-3.0-only
// Movement Styles: its page in the Mods menu, its buttons, and the keyboard and mouse. Built like Web Shooters' settings.c.
//
// Core's bindings have no default key (the player picks one in the menu), so the keys portable-mods' sandbox uses are read here: Space jump,
// C or left Ctrl crouch, Q the third button, the wheel up for a tap of the forward key and down for a jump. F3 switches it on and off: of the F keys
// Fritchii uses F2, F4, F5, F6, F9 and F10, and Web Shooters F7 and F8.
#include "game.h"

#define BIND(label, help, buttons) { KAE_BINDING, label, help, 0, 0, 0, 0, 0, 0, buttons, buttons, 0, 0 }
#define NUM(label, help, def, lo, hi, step) { KAE_NUMBER, label, help, def, def, lo, hi, step, 0, 0, 0, changed, 0 }
#define TOG(label, help, def) { KAE_TOGGLE, label, help, def, def, 0, 0, 0, 0, 0, 0, changed, 0 }
#define PICK(label, help, def, last, names) { KAE_CHOICE, label, help, def, def, 0, last, 0, names, 0, 0, changed, 0 }

static void changed(KaeItem *item, void *user);
static void now(KaeItem *item, void *user);
static void bound(KaeItem *item, void *user);

static const char *const STYLES[] = { "Quake", "Quake CPMA", "Bhop (Half-Life)", "Apex Legends", "Deadlock", "Everything" };   // in qm_preset_id_t's order
static const char *const JUMPS[] = { "The game's own jump button", "The one set above" };
static const char *const CROUCHES[] = { "The game's put away button", "The one set above" };
static const char *const HOPS[] = { "On", "Only in the styles that had it", "Off" };
static const char *const MOVES[] = { "By position", "By velocity" };
static const char *const READOUTS[] = { "Off", "Speed", "Speed and details" };

enum { ON, STYLE, TOGGLE, NEXT, JUMP, CROUCH, SPECIAL, JUMP_OWN, CROUCH_OWN, JUMP2, ACTION, TARGET, KEYS, HELP, FLICK, HOP, HEIGHT, TOP, SIZE, CLIMB, GLIDE, GRAPPLE, DAMAGE, READOUT, MOVE, TURN, DETAILS, COUNT };
static KaeItem items[] = {
    [ON]       = { KAE_ACTION, "Switch on / off now", "The same as the buttons below. It starts switched off.", 0, 0, 0, 0, 0, 0, 0, 0, now, 0 },
    [STYLE]    = PICK("Style", "How Link moves while it is on.", QM_PRESET_HALF_LIFE, QM_PRESET_COUNT - 1, STYLES),
    [TOGGLE]   = BIND("On / off", "Also F3.", KAE_L | KAE_DOWN),
    [NEXT]     = BIND("Next style", 0, KAE_L | KAE_UP),
    [JUMP]     = { KAE_BINDING, "Jump (hold to hop on)", "The game's own: X, or B with its option Swap Jump Controls. Also Space and the wheel down.", 0, 0, 0, 0, 0, 0, KAE_X, KAE_X, bound, 0 },
    [CROUCH]   = { KAE_BINDING, "Crouch / slide", "The game's put away: B, or X with Swap Jump Controls. Only while he moves. Also C, left Ctrl.", 0, 0, 0, 0, 0, 0, KAE_B, KAE_B, bound, 0 },
    [SPECIAL]  = BIND("Grapple / dash / ledge boost", "Also Q. Only styles that have one take it from the game; R still opens the item bar.", KAE_L),
    [JUMP_OWN] = PICK("Jump is on", "Goes by itself to the one above when you pick a button there.", 0, 1, JUMPS),
    [CROUCH_OWN] = PICK("Crouch is on", "Goes by itself to the one above when you pick a button there.", 0, 1, CROUCHES),
    [JUMP2]    = BIND("Jump while another mod has that button", "Only then, and only if it is free itself; else the mod finds another. The screen says which.", KAE_X),
    [ACTION]   = BIND("The game's action button", "On the ground it gives Link back for a moment. Held to dash, only until he runs.", KAE_A),
    [TARGET]   = BIND("The game's targeting button", "On the ground Link is the game's while it is held, shield included.", KAE_ZL),
    [KEYS]     = TOG("Keyboard and mouse keys", "Off: only the buttons above and the keys you give them.", 1),
    [HELP]     = TOG("Air strafe help for the stick", "Push the stick where you want to go; it turns the view for you.", 1),
    [FLICK]    = TOG("Tap strafe with the stick", "Apex: flick the stick right after a jump to turn sharply.", 1),
    [HOP]      = PICK("Hold jump to hop on", "Apex and Deadlock themselves want a press for each jump.", 0, 2, HOPS),
    [HEIGHT]   = NUM("Jump height (%)", "100 = the style's own, about 1.1 to 1.3 metres.", 100, 50, 300, 10),
    [TOP]      = NUM("Top speed (m/s)", "Child Link's own run is about 4.5. The styles themselves know no limit below 60.", 30, 10, 60, 5),
    [SIZE]     = NUM("Size of the movement (%)", "100 = a metre there is a metre here. Smaller: slower and lower jumps.", 100, 50, 200, 5),
    [CLIMB]    = TOG("Apex: climb and mantle", "Jump at a wall up to three metres high (less for the child).", 1),
    [GLIDE]    = NUM("Apex: superglide help (ms)", "How long after the jump the crouch may come. 0 = the very next moment, as in Apex.", 80, 0, 200, 10),
    [GRAPPLE]  = TOG("Apex: grapple", 0, 1),
    [DAMAGE]   = TOG("Fall damage", "Off: no fall hurts while the mod moves him.", 1),
    [READOUT]  = PICK("Speed readout", 0, 1, 2, READOUTS),
    [MOVE]     = PICK("Link is moved", "Try the other one if he shakes or gets stuck.", 0, 1, MOVES),
    [TURN]     = TOG("Turn Link in the air", "Off: the game keeps his heading.", 1),
    [DETAILS]  = TOG("Detailed log", "A line for every jump, slide and so on.", 1),
};
_Static_assert(sizeof items / sizeof *items == COUNT && sizeof STYLES / sizeof *STYLES == QM_PRESET_COUNT, "items");

static bool now_asked;
static void now(KaeItem *item, void *user) { (void)item, (void)user; now_asked = true; }

static int value(int item) {                    // inside its limits whatever the settings file says
    int v = items[item].value;
    return v < items[item].min ? items[item].min : v > items[item].max ? items[item].max : v;
}

static void changed(KaeItem *item, void *user) {
    (void)item, (void)user;
    mv_tune = (MvTune){ .style = value(STYLE), .size = (float)value(SIZE) / 100, .top = (float)value(TOP), .glide_help = (float)value(GLIDE) / 1000,
                        .auto_hop = value(HOP) == 0 ? 1 : value(HOP) == 1 ? -1 : 0, .jump = (float)value(HEIGHT) / 100, .strafe_help = items[HELP].value, .stick_taps = items[FLICK].value,
                        .climb = items[CLIMB].value, .grapple = items[GRAPPLE].value, .fall_damage = items[DAMAGE].value, .details = items[DETAILS].value };
}

// ---- his buttons follow the game's ----
// Versions before 0.2.1 had jump on ZR and crouch on R and wrote that into the settings file. Read from there (no menu is open) these two are the
// old defaults, not a choice. Anything else is one, and so is every button picked in the menu.
static void bound(KaeItem *item, void *user) {
    (void)user;
    bool jump = item == &items[JUMP], old = !kae_menu_open() && item->binding == (jump ? KAE_ZR : KAE_R);
    items[jump ? JUMP_OWN : CROUCH_OWN].value = !old && item->binding != item->def_binding;
}

static uint64_t game_jump = KAE_X;

void settings_game_buttons(bool swapped) {
    uint64_t jump = swapped ? KAE_B : KAE_X, away = swapped ? KAE_X : KAE_B;
    KaeItem *j = &items[JUMP], *c = &items[CROUCH];
    j->def_binding = jump, c->def_binding = away;
    game_jump = jump;
    if (!items[JUMP_OWN].value)
        j->binding = items[CROUCH_OWN].value && c->binding == jump ? away : jump;       // never both on one button
    if (!items[CROUCH_OWN].value)
        c->binding = j->binding == away ? jump : away;
}

bool settings_start(void) {
    changed(0, 0);
    return kae_settings("Movement Styles", items, COUNT) == KAE_OK;
}

const char *settings_style_name(void) { return STYLES[value(STYLE)]; }
const char *settings_next_style(void) {
    items[STYLE].value = (value(STYLE) + 1) % QM_PRESET_COUNT;
    changed(0, 0);
    return settings_style_name();
}
bool settings_has_special(void) {
    int s = value(STYLE);
    return (s == QM_PRESET_APEX_LEGENDS && (items[GRAPPLE].value || items[CLIMB].value)) || s == QM_PRESET_DEADLOCK || s == QM_PRESET_CUSTOM;
}
bool settings_move_by_velocity(void) { return items[MOVE].value == 1; }
bool settings_turn(void) { return items[TURN].value; }
bool settings_fall_damage(void) { return items[DAMAGE].value; }
bool settings_details(void) { return items[DETAILS].value; }
int settings_readout(void) { return value(READOUT); }

// ---- keyboard and mouse ----
typedef struct { int64_t sample; uint32_t modifiers, attributes; uint64_t keys[4]; } Keyboard;   // bit n = USB HID usage n
typedef struct { int64_t sample; int32_t x, y, dx, dy, wheel_x, wheel_y; uint32_t buttons, attributes; } Mouse;
_Static_assert(sizeof(Keyboard) == 0x30 && sizeof(Mouse) == 0x28, "hid states");
void hid_keyboard_start(void) __asm__("_ZN2nn3hid18InitializeKeyboardEv");
void hid_keyboard(Keyboard *out) __asm__("_ZN2nn3hid16GetKeyboardStateEPNS0_13KeyboardStateE");
int hid_mouse(Mouse *out, int count) __asm__("_ZN2nn3hid14GetMouseStatesEPNS0_10MouseStateEi");
enum { KEY_A = 0x04, KEY_C = 0x06, KEY_D = 0x07, KEY_Q = 0x14, KEY_S = 0x16, KEY_W = 0x1A, KEY_SPACE = 0x2C, KEY_F3 = 0x3C, KEY_CTRL = 0xE0 };

static unsigned keys_now;

void settings_read_keys(bool allowed) {
    static int64_t wheel_seen;
    keys_now = 0;
    if (!allowed || !items[KEYS].value)
        return;
    if (kae_has("keyboard")) {
        static bool ready;
        if (!ready) {                           // reading before this call stops the game
            ready = true;
            hid_keyboard_start();
        }
        Keyboard k = { 0 };
        hid_keyboard(&k);
#define DOWN(key) (k.keys[(key) >> 6] >> ((key) & 63) & 1)
        keys_now = (DOWN(KEY_F3) ? KEY_TOGGLE : 0) | (DOWN(KEY_SPACE) ? KEY_JUMP : 0) | (DOWN(KEY_C) || DOWN(KEY_CTRL) ? KEY_CROUCH : 0) |
                   (DOWN(KEY_Q) ? KEY_SPECIAL : 0) | (DOWN(KEY_W) || DOWN(KEY_A) || DOWN(KEY_S) || DOWN(KEY_D) ? KEY_WALK : 0);
#undef DOWN
    }
    Mouse m[8] = { { 0 } };
    int n = hid_mouse(m, 8);
    int64_t newest = wheel_seen;
    for (int i = 0; i < n && i < 8; i++) {      // every notch since the last frame, not only what the newest reading has
        if (m[i].sample <= wheel_seen)
            continue;
        newest = m[i].sample > newest ? m[i].sample : newest;
        keys_now |= m[i].wheel_y > 0 ? KEY_WHEEL_UP : m[i].wheel_y < 0 ? KEY_WHEEL_DOWN : 0;
    }
    wheel_seen = newest;
}

// Held, from its buttons or its key, unless another mod took the buttons for itself
static bool held(int item, const KaeInput *seen, const KaeInput *real) {
    uint64_t mine = items[item].binding;
    return kae_binding_held(&items[item]) && !(mine && (real->buttons & mine) == mine && (seen->buttons & mine) != mine);
}
static bool whole(uint64_t mask, const KaeInput *in) { return mask && (in->buttons & mask) == mask; }
enum { DPAD = KAE_LEFT | KAE_UP | KAE_RIGHT | KAE_DOWN };

// ---- another mod has the jump button (it was set to ZR, and Web Shooters are on): a free one jumps meanwhile ----
static uint64_t others;                         // of the buttons below, those another mod kept for itself at their last press
static uint64_t second_jump(void) {             // 0: the first one is free
    uint64_t jump = items[JUMP].binding, free[] = { items[JUMP2].binding, game_jump, KAE_ZR, KAE_L3 };
    if (!jump || (others & jump) != jump)
        return 0;
    for (unsigned i = 0; i < sizeof free / sizeof *free; i++)
        if (free[i] && free[i] != jump && !(free[i] & others) && free[i] != items[CROUCH].binding && free[i] != items[SPECIAL].binding)
            return free[i];
    return 0;
}

// Only at a press, and only when nothing else is kept from the game: a web that has Link, or the emote wheel, takes all buttons for a while, and that
// says nothing about this one.
static void look_for_taken(const KaeInput *seen, const KaeInput *real, bool his_own) {
    static uint64_t before;
    uint64_t fresh = real->buttons & ~before, kept = real->buttons & ~seen->buttons & 0xFFFF;
    before = real->buttons;
    uint64_t each[] = { items[JUMP].binding, items[JUMP2].binding, game_jump, KAE_ZR, KAE_L3 };
    for (unsigned i = 0; i < sizeof each / sizeof *each; i++)
        if (whole(each[i], seen))
            others &= ~each[i];
        else if (whole(each[i], real) && fresh & each[i] && his_own && !(kept & ~each[i]))
            others |= each[i];
}

bool settings_jump_moved(void) { return second_jump() != 0; }
bool settings_jump_seen(const KaeInput *seen) { return whole(second_jump() ? second_jump() : items[JUMP].binding, seen); }
const char *settings_jump_name(void) {
    static const struct { uint64_t bit; const char *name; } NAMES[] = {
        { KAE_A, "A" }, { KAE_B, "B" }, { KAE_X, "X" }, { KAE_Y, "Y" }, { KAE_L3, "L3" }, { KAE_R3, "R3" }, { KAE_L, "L" }, { KAE_R, "R" }, { KAE_ZL, "ZL" }, { KAE_ZR, "ZR" },
        { KAE_LEFT, "D-pad left" }, { KAE_UP, "D-pad up" }, { KAE_RIGHT, "D-pad right" }, { KAE_DOWN, "D-pad down" } };
    uint64_t b = second_jump() ? second_jump() : items[JUMP].binding;
    for (unsigned i = 0; i < sizeof NAMES / sizeof *NAMES; i++)
        if (NAMES[i].bit == b)
            return NAMES[i].name;
    return "your own choice of buttons";
}

unsigned settings_held(const KaeInput *seen, const KaeInput *real, bool his_own) {
    look_for_taken(seen, real, his_own);
    uint64_t second = second_jump();
    unsigned out = keys_now | (held(TOGGLE, seen, real) ? KEY_TOGGLE : 0) | (held(NEXT, seen, real) ? KEY_STYLE : 0) | (held(JUMP, seen, real) || (whole(second, real) && whole(second, seen)) ? KEY_JUMP : 0) |
                   (held(CROUCH, seen, real) ? KEY_CROUCH : 0);
    if (held(SPECIAL, seen, real) && !(real->buttons & DPAD & ~items[SPECIAL].binding))     // L with the D-pad is a combination, of this mod or another
        out |= KEY_SPECIAL;
    return out | (whole(items[ACTION].binding, real) ? KEY_ACT : 0) | (whole(items[TARGET].binding, real) ? KEY_TARGET : 0);
}

unsigned settings_asked(void) {
    bool asked = now_asked && !kae_menu_open();
    now_asked = asked ? false : now_asked;
    return asked ? KEY_TOGGLE : 0;
}

// What the game doesn't get to see: a combination while all of it is held, and the style's buttons while it is on. The crouch button only while the
// mod moves him, so standing still it puts his things away as always.
void settings_hide(KaeInput *seen, const KaeInput *real, bool on, bool style_buttons, bool holding, bool targeting) {
    static uint64_t left, before;               // held when they stopped being the style's (hopping into water): no new press for the game, until let go
    uint64_t mine = 0;
    if (style_buttons && !kae_menu_open())
        for (int i = JUMP; i <= SPECIAL; i++)
            if (whole(items[i].binding, real) && (i != CROUCH || holding) && (i != SPECIAL || settings_has_special()))
                mine |= items[i].binding;
    if (style_buttons && !kae_menu_open() && whole(second_jump(), real))
        mine |= second_jump();
    if (real->connected && (real->controller == 0 || real->controller == 0x20)) {
        left = (left | (before & ~mine)) & real->buttons & (targeting ? items[JUMP].binding | second_jump() : ~0ull);
        before = mine;
    }
    seen->buttons &= ~left;
    if (kae_menu_open())
        return;
    if (whole(items[TOGGLE].binding, real))
        seen->buttons &= ~items[TOGGLE].binding;
    if (on && whole(items[NEXT].binding, real))
        seen->buttons &= ~items[NEXT].binding;
    seen->buttons &= ~mine;
}
