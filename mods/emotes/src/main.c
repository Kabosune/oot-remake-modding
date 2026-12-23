// Emotes on KaeGae Core: Link plays one emote, from a clip file on the SD card.
//
//   input        the button combination, and whether the player wants anything else (which ends the emote; the game always gets that)
//   player_move  is he free, has he moved, is he hurt: starts and ends the emote, and says what his bones do now
//   (the game)   works out his model: pose.c puts the emote on his bones just before that
//   frame        notices a pause or a loading screen, where player_move stops
// Nothing about Link himself is changed: not his place, his state or a save. Only his picture dances.
#include "emotes.h"

#define VERSION "0.2.0"
#define AT(p, off, type) (*(type *)((char *)(p) + (off)))

enum { QUIET_FRAMES = 3 };                  // frames without Link's movement update: paused or loading
#define FADE_IN 0.2f
#define FADE_OUT 0.15f
#define STICK 9000                          // of 32767: he starts to walk
enum { CAMERA = KAE_R3 };                   // may be pressed while he dances, like the right stick

// What he is busy with (docs/physics-rays.md), offsets in 1.1.1
enum { RIDING_PTR = 0x84e9cfa8 - 0x80020000, PARTS_BASE = 0x2B8, PARTS_PLAYER = 0x358, PLAYER_STATUS = 0xE4C, BASE_LIFE = 0x1C10,
       BODY_FLAGS = 0x70, CCT_RESULTS = 0x48, EVENT_RUNNING = 0x68 };
static const struct { uint32_t bits; const char *why; } STATUS[] = {
    { 0x00000008 | 0x20000000, "he is hurt or grabbed" }, { 0x00000004, "he is carrying something" }, { 0x00004200, "he is climbing" },
    { 0x00002C00, "he is on a ledge" }, { 0x039F8000, "he is in the water" }, { 0x40000000, "he is gliding or diving" }, { 0x00600000, "he is changing boots" },
};

enum { PLAY, DETAILS, ITEMS };
static KaeItem items[ITEMS] = {
    [PLAY] = { KAE_BINDING, "Play / stop the emote", "Moving, or any other button, stops it too.", 0, 0, 0, 0, 0, 0, KAE_L | KAE_X, KAE_L | KAE_X, 0, 0 },
    [DETAILS] = { KAE_TOGGLE, "Detailed log", "Bones, feet and time taken, four times a second, for testing.", 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 },
};

float tick_seconds;
static struct {
    bool ready, playing;
    void *actor;
    float t, weight;                        // seconds into the emote; how much of it his bones show
    float from[3];                          // where he stood when it began
    int life, since_move, bad_frames;
    uint64_t tick;
    float log_wait, longest;
    int frames;
    // from the input event, for the next player_move
    bool was_held, asked, other;
    uint64_t still_down;                    // buttons held since before the emote began: not a wish to stop it
} m = { .since_move = 1000 };
static void **event_mgr;
static char *base;

static bool readable(const void *p, size_t size) { return (uintptr_t)p > 0x10000 && !((uintptr_t)p & 3) && kae_readable(p, size); }
static float size_of(float v) { return v < 0 ? -v : v; }

// ---- Link ----
static char *part(void *actor, int which, int back, size_t size) {    // one of his components, if it really is his
    int64_t at = kae_field("Actor.components");
    char *parts = at < 0 ? 0 : AT(actor, at, char *);
    char *p = readable(parts, PARTS_PLAYER + 8) ? AT(parts, which, char *) : 0;
    return readable(p, size) && AT(p, back, void *) == actor ? p : 0;
}

static int life_of(void *actor) {           // quarters of hearts; -1: not known
    char *character = part(actor, PARTS_BASE, 0x1340, BASE_LIFE + 8), *life = character ? AT(character, BASE_LIFE, char *) : 0;
    return readable(life, 12) ? AT(life, 8, int32_t) : -1;
}

static bool on_ground(const KaePlayer *link) {
    char *results = readable(link->controller, CCT_RESULTS + 8) ? AT(link->controller, CCT_RESULTS, char *) : 0;
    uint32_t slot = readable(results, 0x60) ? AT(results, 0x58, uint32_t) : 3;
    char *result = slot < 3 ? AT(results, 0x40 + slot * 8, char *) : 0;
    return readable(result, 0x14) && AT(result, 0x10, uint32_t) == 0;
}

// Why he can't dance right now, or null. What can't be read counts as a reason: better no emote than one at the wrong time
static const char *busy(const KaePlayer *link) {
    if (kae_menu_open())
        return "the Mods menu is open";
    if (!readable(link->body, BODY_FLAGS + 4) || AT(link->body, BODY_FLAGS, uint32_t) & (1u << 11 | 1u << 6))
        return "the game holds him";
    int life = life_of(link->actor);
    if (life <= 0)
        return life < 0 ? "his hearts can't be read" : "he is dead";
    char *mgr = readable(event_mgr, 8) ? *event_mgr : 0;
    if (!readable(mgr, EVENT_RUNNING + 8))
        return "events can't be read";
    if (AT(mgr, EVENT_RUNNING, uint64_t))
        return "an event or a talk";
    char *ride = AT(base, RIDING_PTR, char *);
    if (readable(ride, 0x58C) && AT(ride, 0x58A, uint16_t) & 8)
        return "he is riding";
    char *player = part(link->actor, PARTS_PLAYER, 0x18, PLAYER_STATUS + 4);
    if (!player)
        return "his state can't be read";
    uint32_t now = AT(player, PLAYER_STATUS, uint32_t);
    for (unsigned i = 0; i < sizeof STATUS / sizeof *STATUS; i++)
        if (now & STATUS[i].bits)
            return STATUS[i].why;
    if (!on_ground(link))
        return "he isn't on the ground";
    return 0;
}

static float speed(const KaePlayer *link) {
    float v[3];
    return kae_player_velocity(link, v) == KAE_OK ? size_of(v[0]) + size_of(v[2]) : 0;
}

// ---- the emote ----
static void stop(const char *why) {
    if (m.playing)
        KAE_LOG("emotes: stopped after %.1f s: %s", (double)m.t, why);
    m.playing = false;
}

static void start_emote(const KaePlayer *link) {
    const char *why = busy(link);
    if (!why && speed(link) > 1.0f)
        why = "he is moving";
    if (!why && !clip_load())
        why = "there is no emote file";
    if (!why)
        why = pose_take(link->actor);
    if (why) {
        KAE_LOG("emotes: not now: %s", why);
        return;
    }
    m.playing = true, m.t = 0, m.life = life_of(link->actor), m.log_wait = 0, m.other = false;
    for (int i = 0; i < 3; i++)
        m.from[i] = link->position[i];
    KAE_LOG("emotes: '%s' starts at %.2f %.2f %.2f", clip.name, (double)m.from[0], (double)m.from[1], (double)m.from[2]);
}

static const char *over(const KaePlayer *link) {
    if (m.other)
        return "the player does something else";
    const char *why = busy(link);
    if (why)
        return why;
    if (life_of(link->actor) < m.life)
        return "he lost health";
    float x = link->position[0] - m.from[0], y = link->position[1] - m.from[1], z = link->position[2] - m.from[2];
    if (x * x + z * z > 0.25f * 0.25f || size_of(y) > 0.25f)
        return "he moved";
    return 0;
}

static void details(float dt) {
    m.log_wait -= dt, m.frames++, m.longest = dt > m.longest ? dt : m.longest;
    if (!items[DETAILS].value || m.log_wait > 0)
        return;
    PoseSeen s = *(PoseSeen *)&pose_seen;
    KAE_LOG("emotes: t %.2f weight %.2f, ankles L %.3f %.3f %.3f R %.3f %.3f %.3f, toes %.3f %.3f, hips %.3f %.3f %.3f, head %.3f, off by %.2f deg",
            (double)m.t, (double)m.weight, (double)s.ankle[0].x, (double)s.ankle[0].y, (double)s.ankle[0].z, (double)s.ankle[1].x, (double)s.ankle[1].y,
            (double)s.ankle[1].z, (double)s.toe[0], (double)s.toe[1], (double)s.hips.x, (double)s.hips.y, (double)s.hips.z, (double)s.head.y, (double)s.wrong);
    static uint32_t before;
    KAE_LOG("emotes: %d updates, model worked out %d times, longest frame %.1f ms, the pose took %.0f us", m.frames, (int)(s.count - before),
            (double)m.longest * 1000, (double)s.us);
    before = s.count, m.frames = 0, m.longest = 0, m.log_wait = 0.25f;
}

static void on_player_move(const KaePlayer *link, void *user) {
    (void)user;
    uint64_t now = os_tick();
    float dt = m.tick ? (float)(now - m.tick) * tick_seconds : 0;
    m.tick = now, m.since_move = 0;
    dt = dt > 0.1f ? 0.1f : dt;
    if (link->actor != m.actor) {           // another area, another Link: the old model is gone
        stop("Link was made again");
        pose_forget();
        m.actor = link->actor, m.weight = 0;
    }
    bool asked = m.asked;
    m.asked = false;
    if (m.playing) {
        const char *why = asked ? "the player pressed it again" : over(link);
        const char *taken = why ? 0 : pose_take(link->actor);        // also finds his model again if it was rebuilt
        if (why || taken)
            stop(why ? why : taken);
    } else if (asked) {
        start_emote(link);
    }
    m.other = false;
    if (!m.playing && m.weight <= 0) {
        pose_show(0, 0);
        pose_release(link->actor);
        return;
    }
    float step = dt / (m.playing ? FADE_IN : -FADE_OUT);
    m.weight = m.weight + step > 1 ? 1 : m.weight + step < 0 ? 0 : m.weight + step;
    m.t += dt;
    int a, b;
    float mix;
    if (m.playing && !clip_at(m.t, &a, &b, &mix))
        stop("it is over");
    pose_show(m.t, m.weight * m.weight * (3 - 2 * m.weight));
    details(dt);
}

static void on_frame(void *user) {
    (void)user;
    if (m.since_move < 1000 && ++m.since_move == QUIET_FRAMES + 1 && (m.playing || m.weight > 0)) {
        stop("the game is paused or loading");
        m.weight = 0, m.tick = 0;
        pose_show(0, 0);
    }
}

// ---- buttons ----
static void on_input(KaeInput *seen, const KaeInput *real, void *user) {
    (void)user;
    if (!real->connected || (real->controller != 0 && real->controller != 0x20))
        return;
    uint64_t combo = items[PLAY].binding, down = real->buttons & 0xFFFF;
    bool held = kae_binding_held(&items[PLAY]), by_buttons = combo && (real->buttons & combo) == combo;
    if (held && !m.was_held && m.since_move <= QUIET_FRAMES)
        m.asked = true, m.still_down = down;
    m.was_held = held;
    m.still_down &= down;
    if (down & ~m.still_down & ~(uint64_t)CAMERA || size_of((float)real->lx) > STICK || size_of((float)real->ly) > STICK)
        m.other = true;
    // the game doesn't get the combination, nor what is left of it while the player lets go of it one button after the other
    if (!kae_menu_open())
        seen->buttons &= ~(by_buttons ? combo : m.still_down & combo);
}

// ---- start ----
static int start(void) {
    const char *build = kae_game_build(), *want = "E0F3CCFA";
    for (int i = 0; i < 8; i++)
        if ((build[i] & ~0x20) != (want[i] & ~0x20)) {
            KAE_LOG("emotes: game version '%s' isn't supported yet (only 1.1.1): doing nothing", kae_game_version());
            return 2;
        }
    int64_t hz = os_tick_frequency();
    event_mgr = (void **)kae_sym("EventMgrPtr"), base = (char *)kae_game_base();
    if (hz < 1000000 || !event_mgr || !pose_init()) {
        KAE_LOG("emotes: something it needs wasn't found in this game: doing nothing");
        return 2;
    }
    tick_seconds = 1.0f / (float)hz;
    if (kae_on_player_move(on_player_move, 0, 10) != KAE_OK || kae_on_frame(on_frame, 0, 0) != KAE_OK || kae_on_input(on_input, 0, 10) != KAE_OK) {
        KAE_LOG("emotes: Core has no player_move event here: doing nothing");
        return 2;
    }
    if (kae_settings("Emotes", items, ITEMS) != KAE_OK)
        KAE_LOG("emotes: Core refused the settings page: L + X it is");
    KAE_LOG("emotes " VERSION ": ready, L + X plays the emote");
    return 0;
}

KAE_MOD("kabosune.emotes", VERSION, start, 0);
