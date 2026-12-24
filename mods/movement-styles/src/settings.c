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

static const char *const STYLES[] = { "Quake", "Quake CPMA", "Bhop (Half-Life)", "Apex Legends", "Deadlock", "Everything" };   // in qm_preset_id_t's order
static const char *const HOPS[] = { "On", "Only in the styles that had it", "Off" };
static const char *const MOVES[] = { "By position", "By velocity" };
static const char *const READOUTS[] = { "Off", "Speed", "Speed and details" };

enum { ON, STYLE, TOGGLE, NEXT, JUMP, CROUCH, SPECIAL, JUMP2, ACTION, TARGET, KEYS, HELP, FLICK, HOP, HEIGHT, TOP, SIZE, CLIMB, GLIDE, GRAPPLE, DAMAGE, READOUT, MOVE, TURN, DETAILS, COUNT };
static KaeItem items[] = {
    [ON]       = { KAE_ACTION, "Switch on / off now", "The same as the buttons below. It starts switched off.", 0, 0, 0, 0, 0, 0, 0, 0, now, 0 },
    [STYLE]    = PICK("Style", "How Link moves while it is on.", QM_PRESET_HALF_LIFE, QM_PRESET_COUNT - 1, STYLES),
    [TOGGLE]   = BIND("On / off", "Also F3.", KAE_L | KAE_DOWN),
    [NEXT]     = BIND("Next style", 0, KAE_L | KAE_UP),
    [JUMP]     = BIND("Jump (hold to hop on)", "Also Space and the mouse wheel down. The game doesn't see it while it is on.", KAE_ZR),
    [CROUCH]   = BIND("Crouch / slide", "Also C and left Ctrl. The game doesn't see it while it is on.", KAE_R),
    [SPECIAL]  = BIND("Grapple / dash / ledge boost", "Also Q. Only the styles that have one of them take it from the game.", KAE_L),
    [JUMP2]    = BIND("Jump while another mod has that button", "Web Shooters shoot with ZR: then this one jumps, and only then the game doesn't see it.", KAE_X),
    [ACTION]   = BIND("The game's action button", "On the ground it gives Link back to the game for a moment.", KAE_A),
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

static bool jump_taken;                         // at its last press another mod kept the jump button for itself
bool settings_jump_taken(void) { return jump_taken; }
uint64_t settings_jump_buttons(void) { return items[JUMP].binding; }

static const char *button_name(uint64_t b) {
    static const struct { uint64_t bit; const char *name; } NAMES[] = {
        { KAE_A, "A" }, { KAE_B, "B" }, { KAE_X, "X" }, { KAE_Y, "Y" }, { KAE_L3, "L3" }, { KAE_R3, "R3" }, { KAE_L, "L" }, { KAE_R, "R" }, { KAE_ZL, "ZL" }, { KAE_ZR, "ZR" },
        { KAE_LEFT, "D-pad left" }, { KAE_UP, "D-pad up" }, { KAE_RIGHT, "D-pad right" }, { KAE_DOWN, "D-pad down" } };
    for (unsigned i = 0; i < sizeof NAMES / sizeof *NAMES; i++)
        if (NAMES[i].bit == b)
            return NAMES[i].name;
    return b ? "your other buttons" : "Space (no button is set)";
}
const char *settings_jump_name(void) { return button_name(items[jump_taken ? JUMP2 : JUMP].binding); }

static bool in_use(int item) {                  // of the style's buttons: is it one now?
    return item == SPECIAL ? settings_has_special() : item == JUMP2 ? jump_taken : true;
}

unsigned settings_held(const KaeInput *seen, const KaeInput *real) {
    if (whole(items[JUMP].binding, real))
        jump_taken = !whole(items[JUMP].binding, seen);
    unsigned out = keys_now | (held(TOGGLE, seen, real) ? KEY_TOGGLE : 0) | (held(NEXT, seen, real) ? KEY_STYLE : 0) | (held(JUMP, seen, real) || (jump_taken && held(JUMP2, seen, real)) ? KEY_JUMP : 0) |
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

// What the game doesn't get to see: a combination while all of it is held, and the style's buttons while it is on.
void settings_hide(KaeInput *seen, const KaeInput *real, bool on, bool style_buttons, bool targeting) {
    static uint64_t left, before;               // held when he became the game's (hopping into water): no new press for the game, until let go
    static bool styled;
    if (real->connected && (real->controller == 0 || real->controller == 0x20)) {
        if (styled && !style_buttons)
            for (int i = JUMP; i <= JUMP2; i++)
                if (whole(items[i].binding, real) && in_use(i))
                    left |= items[i].binding & before;
        left = targeting ? 0 : left & real->buttons;
        styled = style_buttons, before = real->buttons;
    }
    seen->buttons &= ~left;
    if (kae_menu_open())
        return;
    if (whole(items[TOGGLE].binding, real))
        seen->buttons &= ~items[TOGGLE].binding;
    if (on && whole(items[NEXT].binding, real))
        seen->buttons &= ~items[NEXT].binding;
    if (!style_buttons)
        return;
    for (int i = JUMP; i <= JUMP2; i++)
        if (whole(items[i].binding, real) && in_use(i))
            seen->buttons &= ~items[i].binding;
}
