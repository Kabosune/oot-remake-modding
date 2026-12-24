// SPDX-License-Identifier: GPL-3.0-only
// Web Shooters: its page in the Mods menu, its buttons, and the keyboard and mouse.
//
// Core's bindings have no default key (the player picks one in the menu), so the original's keys are read here:
// F8 on / off, left mouse button shoot, F7 camera (the original's F9 also switches Fritchii's GPU accuracy), Space jump off a skid.
#include "game.h"

#define BIND(label, help, buttons) { KAE_BINDING, label, help, 0, 0, 0, 0, 0, 0, buttons, buttons, 0, 0 }
#define NUM(label, help, def, lo, hi, step) { KAE_NUMBER, label, help, def, def, lo, hi, step, 0, 0, 0, changed, 0 }
#define TOG(label, help, def) { KAE_TOGGLE, label, help, def, def, 0, 0, 0, 0, 0, 0, changed, 0 }
#define PICK(label, help, def, last, names) { KAE_CHOICE, label, help, def, def, 0, last, 0, names, 0, 0, changed, 0 }

// The choices of Animations. 0 and 1 are what they were when it was a switch, so saved settings keep their meaning.
static const char *const STYLES[] = { "Off", "Full", "Minimal" };

static void changed(KaeItem *item, void *user);
static void wear(KaeItem *item, void *user);

static const char *const MOVES[] = { "By position", "By velocity" }, *const LOOKS[] = { "Webs", "Hookshot" };

enum { WEAR, LOOK, TOGGLE, SHOOT, CAMERA_KEY, JUMP, KEYS, POSES, WEBS, BLOCK, SCALE, RANGE, SWING, GRAVITY, WAIT, CAMERA, CAMERA_POWER, VOLUME, OWN_SOUNDS, MARKER, DUST, WRIST, LAG,
       MOVE, TURN, OVERLAY, DETAILS, COUNT };
static KaeItem items[] = {
    [WEAR]         = { KAE_ACTION, "Put on / take off now", "The same as the buttons below.", 0, 0, 0, 0, 0, 0, 0, 0, wear, 0 },
    [LOOK]         = PICK("Swing with", "Hookshot: he holds it, and its chain is shot instead of a web. Only a look. Needs Animations and Webs on.", 0, 1, LOOKS),
    [TOGGLE]       = BIND("Put on / take off", "Also F8.", KAE_L | KAE_RIGHT),
    [SHOOT]        = BIND("Shoot a web (hold)", "Also the left mouse button. Let go to fly off. The game doesn't see it while they are on.", KAE_ZR),
    [CAMERA_KEY]   = BIND("Swing camera on / off", "Also F7.", KAE_L | KAE_LEFT),
    [JUMP]         = BIND("Jump off a skid", "Also Space.", KAE_A),
    [KEYS]         = TOG("F8, F7, Space and left mouse", "Off: only the buttons above and the keys you give them.", 1),
    [POSES]        = PICK("Animations", "Full: tricks and all. Minimal: one calm pose, one hand on the web. Off: the game's own moves.", 1, 2, STYLES),
    [WEBS]         = TOG("Webs", "Off: he still swings, but no web is drawn.", 1),
    [BLOCK]        = TOG("Keep the shoot button from the game", "Off: the game sees it too, so he may also raise his shield or shoot.", 1),
    [SCALE]        = NUM("Size of the world (%)", "100 = made for a GTA city. Smaller: shorter webs, slower swings.", 100, 25, 200, 5),
    [RANGE]        = NUM("Web range (%)", "How far a web reaches.", 100, 25, 300, 5),
    [SWING]        = NUM("Swing strength (%)", "How hard the stick pushes a swing.", 100, 25, 300, 5),
    [GRAVITY]      = NUM("Gravity (%)", "While the web shooters hold Link.", 100, 25, 200, 5),
    [WAIT]         = NUM("Wait between webs (tenths of a second)", "Short waits let you climb without end.", 15, 0, 50, 1),
    [CAMERA]       = TOG("Swing camera", "Moves back and widens with speed.", 1),
    [CAMERA_POWER] = NUM("Swing camera strength (%)", 0, 100, 10, 200, 10),
    [VOLUME]       = NUM("Sound volume (%)", 0, 100, 0, 200, 10),
    [OWN_SOUNDS]   = TOG("Own sounds", "Off: the game's own sounds that come closest.", 1),
    [MARKER]       = TOG("Aim marker", "Shows where a web would stick.", 1),
    [DUST]         = TOG("Dust", "On landings and wall hits.", 1),
    [WRIST]        = TOG("Cuffs on his wrists", "They need the poses. For testing: do they stay on his arms at speed?", 0),
    [LAG]          = NUM("Web timing (frames)", "If webs swim against the world while the camera turns, try another one.", 1, 0, 3, 1),
    [MOVE]         = PICK("Link is moved", "Try the other one if he shakes or gets stuck.", 0, 1, MOVES),
    [TURN]         = TOG("Turn Link", "Off: the game keeps his heading.", 1),
    [OVERLAY]      = TOG("Debug overlay", "Mode, speed, the last ray, our time per frame, parts that are off.", 0),
    [DETAILS]      = TOG("Detailed log", "A line twice a second while Link is held.", 1),
};
_Static_assert(sizeof items / sizeof *items == COUNT, "items");

static int wear_asked;

static void wear(KaeItem *item, void *user) { (void)item, (void)user; wear_asked = 1; }

static float part(int item) {   // a % setting as a factor, inside its limits whatever the settings file says
    int v = items[item].value;
    v = v < items[item].min ? items[item].min : v > items[item].max ? items[item].max : v;
    return (float)v / 100.0f;
}

static void changed(KaeItem *item, void *user) {
    (void)item, (void)user;
    web_tune = (WebTune){ part(SCALE), part(RANGE), part(SWING), part(GRAVITY), part(WAIT) * 10 / 1.5f, items[CAMERA].value ? part(CAMERA_POWER) : 0 };
    int lag = items[LAG].value;
    web_opt_aim = items[MARKER].value != 0, web_opt_dust = items[DUST].value != 0, web_opt_own_sounds = items[OWN_SOUNDS].value != 0;
    web_opt_hookshot = items[LOOK].value == 1;
    web_opt_wrist = items[WRIST].value != 0;
    web_opt_lag = lag < 0 ? 0 : lag > 3 ? 3 : lag;
}

bool settings_start(void) {
    changed(0, 0);
    return kae_settings("Web Shooters", items, COUNT) == KAE_OK;
}

float settings_volume(void) { return part(VOLUME); }
bool settings_move_by_velocity(void) { return items[MOVE].value == 1; }
bool settings_turn(void) { return items[TURN].value; }
bool settings_poses(void) { return items[POSES].value; }
bool settings_minimal(void) { return items[POSES].value == 2; }
bool settings_webs(void) { return items[WEBS].value; }
bool settings_overlay(void) { return items[OVERLAY].value; }
bool settings_details(void) { return items[DETAILS].value; }

// ---- keyboard and mouse ----
typedef struct { int64_t sample; uint32_t modifiers, attributes; uint64_t keys[4]; } Keyboard;   // bit n = USB HID usage n
typedef struct { int64_t sample; int32_t x, y, dx, dy, wheel_x, wheel_y; uint32_t buttons, attributes; } Mouse;
_Static_assert(sizeof(Keyboard) == 0x30 && sizeof(Mouse) == 0x28, "hid states");
void hid_keyboard_start(void) __asm__("_ZN2nn3hid18InitializeKeyboardEv");
void hid_keyboard(Keyboard *out) __asm__("_ZN2nn3hid16GetKeyboardStateEPNS0_13KeyboardStateE");
int hid_mouse(Mouse *out, int count) __asm__("_ZN2nn3hid14GetMouseStatesEPNS0_10MouseStateEi");
enum { KEY_SPACE = 0x2C, KEY_F7 = 0x40, KEY_F8 = 0x41 };

static unsigned keys_now, was;   // WEB_IN_ bits

void settings_read_keys(bool allowed, bool worn) {
    keys_now = 0;
    if (!allowed || !items[KEYS].value)
        return;
    if (kae_has("keyboard")) {
        static bool ready;
        if (!ready) {   // reading before this call stops the game
            ready = true;
            hid_keyboard_start();
        }
        Keyboard k = { 0 };
        hid_keyboard(&k);
        keys_now |= (k.keys[KEY_F8 >> 6] >> (KEY_F8 & 63) & 1 ? WEB_IN_TOGGLE : 0) |
                    (k.keys[KEY_F7 >> 6] >> (KEY_F7 & 63) & 1 ? WEB_IN_CAMERA : 0) |
                    (k.keys[KEY_SPACE >> 6] >> (KEY_SPACE & 63) & 1 ? WEB_IN_JUMP : 0);
    }
    Mouse m = { 0 };
    if (worn && hid_mouse(&m, 1) > 0 && m.buttons & 1)
        keys_now |= WEB_IN_FIRE;
}

// Held, from its buttons or its key, unless another mod took the buttons for itself (FPV Drone flying)
static bool held(int item, const KaeInput *seen, const KaeInput *real) {
    uint64_t mine = items[item].binding;
    if (!kae_binding_held(&items[item]))
        return false;
    return !(mine && (real->buttons & mine) == mine && (seen->buttons & mine) != mine);
}

unsigned settings_pressed(const KaeInput *seen, const KaeInput *real) {
    unsigned now = keys_now;
    now |= (held(TOGGLE, seen, real) ? WEB_IN_TOGGLE : 0) | (held(CAMERA_KEY, seen, real) ? WEB_IN_CAMERA : 0) |
           (held(JUMP, seen, real) ? WEB_IN_JUMP : 0) | (held(SHOOT, seen, real) ? WEB_IN_FIRE : 0);
    unsigned out = (now & ~was) | (now & WEB_IN_FIRE);
    was = now;
    if (wear_asked && !kae_menu_open())
        wear_asked = 0, out |= WEB_IN_TOGGLE;
    return out;
}

// What the game doesn't get to see. A combination only while all of it is held; the shoot button only while the web
// shooters are on (and never with its switch off); and while they hold Link everything he could start something with, but not the camera stick or + and -.
void settings_hide(KaeInput *seen, const KaeInput *real, bool worn, bool holds) {
    if (kae_menu_open())
        return;
    uint64_t toggle = items[TOGGLE].binding, camera = items[CAMERA_KEY].binding, shoot = items[SHOOT].binding;
    if (toggle && (real->buttons & toggle) == toggle)
        seen->buttons &= ~toggle;
    if (worn && camera && (real->buttons & camera) == camera)
        seen->buttons &= ~camera;
    uint64_t through = items[BLOCK].value ? 0 : seen->buttons & shoot;
    if (worn && shoot && (real->buttons & shoot) == shoot)
        seen->buttons &= ~shoot;
    if (holds) {
        seen->buttons &= KAE_PLUS | KAE_MINUS | KAE_R3 | KAE_RS_LEFT | KAE_RS_UP | KAE_RS_RIGHT | KAE_RS_DOWN;
        seen->lx = seen->ly = 0;
    }
    seen->buttons |= through;
}
