// SPDX-License-Identifier: GPL-3.0-only
// Emotes on KaeGae Core: a wheel of dances from the SD card, Link's body, and a song to go with it.
//
//   input        the button combination and the stick for the wheel, and whether the player wants anything else (which ends the dance)
//   player_move  is he free, has he moved, is he hurt: starts and ends the dance, and says what his bones do now
//   (the game)   works out his model: pose.c puts the dance on his bones just before that
//   frame        notices a pause or a loading screen, where player_move stops
//   draw         the wheel and its messages (wheel.c)
// Reading files and feeding the music have threads of their own (pack.c, music.c). Nothing about Link himself is changed: not his place,
// his state or a save. Only his picture dances.
#include "emotes.h"
#include <kae_svc.h>             // the registers a system call may change

#define VERSION "0.3.0"
#define AT(p, off, type) (*(type *)((char *)(p) + (off)))

enum { QUIET_FRAMES = 3 };                  // frames without Link's movement update: paused or loading
#define FADE_IN 0.2f
#define FADE_OUT 0.15f
#define STICK 9000                          // of 32767: he starts to walk
enum { CAMERA = KAE_R3 };                   // may be pressed while he dances, like the right stick

// What he is busy with (docs/physics-rays.md), offsets in 1.1.1
enum { RIDING_PTR = 0x84e9cfa8 - 0x80020000, PARTS_BASE = 0x2B8, PARTS_PLAYER = 0x358, PLAYER_STATUS = 0xE4C, BASE_LIFE = 0x1C10,
       BODY_FLAGS = 0x70, CCT_RESULTS = 0x48, EVENT_RUNNING = 0x68,
       PARTS_LIFTER = 0x2C8, LIFTER_STATE = 0x2B0 };      // 0: his hands are free, 2: he lifts, others: something is in them
static const struct { uint32_t bits; const char *why; } STATUS[] = {
    { 0x00000008 | 0x20000000, "he is hurt, grabbed or busy" }, { 0x00000004, "he is carrying something" }, { 0x00004200, "he is climbing" },
    { 0x00002C00, "he is on a ledge" }, { 0x039F8000, "he is in the water" }, { 0x40000000, "he is gliding or diving" }, { 0x00600000, "he is changing boots" },
};

enum { OPEN, MUSIC, VOLUME, QUIET, DETAILS, ITEMS };
static KaeItem items[ITEMS] = {
    [OPEN] = { KAE_BINDING, "Emote wheel", "Hold it, pick with a stick, let go to dance. Moving or any button ends a dance.", 0, 0, 0, 0, 0, 0,
               KAE_DOWN, KAE_DOWN, 0, 0 },
    [MUSIC] = { KAE_TOGGLE, "Music", "The song that comes with a dance.", 1, 1, 0, 0, 0, 0, 0, 0, 0, 0 },
    [VOLUME] = { KAE_NUMBER, "Music volume", "In percent, next to the game's own sounds.", 45, 45, 0, 100, 5, 0, 0, 0, 0, 0 },
    [QUIET] = { KAE_TOGGLE, "Quieten the game's music", "Only while a dance has its own song.", 1, 1, 0, 0, 0, 0, 0, 0, 0, 0 },
    [DETAILS] = { KAE_TOGGLE, "Detailed log", "Bones, feet, music and time taken, four times a second, for testing.", 0, 0, 0, 0, 0, 0, 0, 0, 0, 0 },
};

typedef enum { IDLE, WAITING, LOADING, DANCING } Phase;     // waiting: chosen, but he still walks or the last dance is fading out
float tick_seconds;
static struct {
    Phase phase;
    int chosen;                             // an index in pack_emote
    float wait;                             // seconds left for it to begin
    bool with_song;
    uint32_t song;
    void *actor;
    double t;                               // seconds into the dance
    float danced;                           // seconds since it began
    float weight, silent;                   // how much of it his bones show; how long the song has kept it waiting
    float from[3];                          // where he stood when it began
    int life, since_move;
    uint64_t tick;
    float log_wait, longest;
    double apart;                           // dance and song, seconds
    int frames;
    // from the input event, for the next player_move
    bool was_held, asked, other;
    bool may_open, refused;                 // he was free at the last player_move; the wheel's buttons were pressed when he wasn't
    int picked;                             // let go of the wheel with this one, -1: none
    uint64_t still_down;                    // buttons held since before it began: not a wish to stop it
    uint64_t eaten;                         // buttons the wheel used: the game gets them when they are pressed again
    uint64_t part_from, stick_from;
    bool page_held;
} m = { .since_move = 1000, .picked = -1 };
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

static const char TALK[] = "an event or a talk";

// Why he can't dance right now, or null. What can't be read counts as a reason: better no emote than one at the wrong time
static const char *busy(const KaePlayer *link) {
    if (kae_menu_open())
        return "the Mods menu is open";
    char *ride = AT(base, RIDING_PTR, char *);
    if (readable(ride, 0x58C) && AT(ride, 0x58A, uint16_t) & 8)
        return "he is riding";
    if (!readable(link->body, BODY_FLAGS + 4) || AT(link->body, BODY_FLAGS, uint32_t) & (1u << 11 | 1u << 6))
        return "the game holds him";
    int life = life_of(link->actor);
    if (life <= 0)
        return life < 0 ? "his hearts can't be read" : "he is dead";
    char *mgr = readable(event_mgr, 8) ? *event_mgr : 0;
    if (!readable(mgr, EVENT_RUNNING + 8))
        return "events can't be read";
    if (AT(mgr, EVENT_RUNNING, uint64_t))
        return TALK;
    char *player = part(link->actor, PARTS_PLAYER, 0x18, PLAYER_STATUS + 4);
    if (!player)
        return "his state can't be read";
    char *parts = AT(link->actor, kae_field("Actor.components"), char *);        // read before, in part()
    char *lifter = readable(parts + PARTS_LIFTER, 8) ? AT(parts, PARTS_LIFTER, char *) : 0;
    if (!readable(lifter, LIFTER_STATE + 4))
        return "his hands can't be read";
    if (AT(lifter, LIFTER_STATE, uint32_t))
        return "he is carrying something";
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

// ---- the dance ----
static void refuse(const char *why) {
    if (why == TALK)                        // the same button moves the choice there: no words over it
        KAE_LOG("emotes: not now: %s", why);
    else
        toast("Not now: ", why, 0);
}
static void end(const char *why) {          // whatever it was doing, for any reason. Also from the frame event
    if (m.phase == DANCING)
        KAE_LOG("emotes: stopped after %.1f s: %s", (double)m.danced, why);
    else if (m.phase != IDLE)
        KAE_LOG("emotes: not started: %s", why);
    m.phase = IDLE;
    music_stop();
    game_music_back();
}

static void choose(int which) {
    const Emote *e = &pack_emote[which];
    end("another one is chosen");
    if (e->problem) {
        toast(e->name, ": ", e->problem);
        return;
    }
    m.chosen = which, m.phase = WAITING, m.wait = 0.6f;
}

static void begin(const KaePlayer *link) {
    const Emote *e = &pack_emote[m.chosen];
    const char *why = pack_failed ? 0 : pose_take(link->actor);
    if (pack_failed || why) {
        end(pack_failed ? pack_failed : why);
        if (why)
            refuse(why);
        else
            toast(e->name, ": ", pack_failed);
        return;
    }
    if (m.with_song && e->music[0] && pack_no_song)
        toast(e->name, ": ", pack_no_song);
    m.with_song = m.with_song && e->music[0] && !pack_no_song;
    if (m.with_song) {
        music_play(m.song, e->volume);
        if (items[QUIET].value)
            game_music_quiet();
    }
    m.phase = DANCING, m.t = 0, m.danced = 0, m.silent = 0, m.apart = 0, m.life = life_of(link->actor), m.log_wait = 0;
    for (int i = 0; i < 3; i++)
        m.from[i] = link->position[i];
    KAE_LOG("emotes: '%s' starts at %.2f %.2f %.2f, %s", e->id, (double)m.from[0], (double)m.from[1], (double)m.from[2], m.with_song ? "with music" : "no music");
}

static const char *over(const KaePlayer *link, const char *not_free) {
    if (m.other)
        return "the player does something else";
    if (not_free)
        return not_free;
    if (life_of(link->actor) < m.life)
        return "he lost health";
    float x = link->position[0] - m.from[0], y = link->position[1] - m.from[1], z = link->position[2] - m.from[2];
    if (x * x + z * z > 0.25f * 0.25f || size_of(y) > 0.25f)
        return "he moved";
    return 0;
}

// The song is the clock: the dance runs on the game's, and is led after what can be heard. Without a song it is on its own.
static void go_on(float dt) {
    double heard, start = (double)clip.loop_from / (double)clip.fps, end_at = (double)clip.frames / (double)clip.fps, loop = end_at - start;
    if (m.with_song && music_time(&heard)) {
        double off = heard - (m.t + (double)dt);
        if (clip.loops) {                   // both go round; only where in the round they are counts
            while (off > loop / 2) off -= loop;
            while (off < -loop / 2) off += loop;
        }
        m.apart = off, m.silent = 0;
        double most = 0.1 * (double)dt, step = off * 2 * (double)dt;
        m.t += (double)dt + (off > 0.15 || off < -0.15 ? off : step > most ? most : step < -most ? -most : step);
    } else if (m.with_song && m.silent < 1 && !music_failed() && !music_lost()) {
        m.silent += dt;                     // it has only just been asked for
        if (m.t > 0)
            m.t += (double)dt;
    } else {
        if (m.with_song) {
            KAE_LOG("emotes: %s: dancing without it", music_lost() ? "the music stopped" : "the music doesn't come");
            m.with_song = false;
            music_stop();
            game_music_back();
        }
        m.t += (double)dt;
    }
    if (m.t < 0)
        m.t = 0;
    while (clip.loops && m.t >= end_at)     // small numbers stay exact
        m.t -= loop;
}

static void details(float dt) {
    m.log_wait -= dt, m.frames++, m.longest = dt > m.longest ? dt : m.longest;
    if (!items[DETAILS].value || m.log_wait > 0)
        return;
    PoseSeen s = *(PoseSeen *)&pose_seen;
    KAE_LOG("emotes: t %.2f weight %.2f, ankles L %.3f %.3f %.3f R %.3f %.3f %.3f, toes %.3f %.3f, hips %.3f %.3f %.3f, head %.3f, off by %.2f deg",
            m.t, (double)m.weight, (double)s.ankle[0].x, (double)s.ankle[0].y, (double)s.ankle[0].z, (double)s.ankle[1].x, (double)s.ankle[1].y,
            (double)s.ankle[1].z, (double)s.toe[0], (double)s.toe[1], (double)s.hips.x, (double)s.hips.y, (double)s.hips.z, (double)s.head.y, (double)s.wrong);
    static uint32_t before;
    int flags = 0, asked = game_music_state(&flags);
    KAE_LOG("emotes: %d updates, model worked out %d times, longest frame %.1f ms, the pose took %.0f us", m.frames, (int)(s.count - before),
            (double)m.longest * 1000, (double)s.us);
    KAE_LOG("emotes: song %.2f s heard, dance %.1f ms behind it, %d holes, fed every %.1f ms at worst; the game's music: asked to be quiet %d times, flags 0x%x",
            (double)music_seen.heard / RATE, m.apart * 1000, (int)music_seen.holes, (double)music_seen.most_late * 1000 / RATE, asked, flags);
    before = s.count, m.frames = 0, m.longest = 0, m.log_wait = 0.25f;
}

static void on_player_move(const KaePlayer *link, void *user) {
    (void)user;
    uint64_t now = os_tick();
    float dt = m.tick ? (float)(now - m.tick) * tick_seconds : 0;
    m.tick = now, m.since_move = 0;
    dt = dt > 0.1f ? 0.1f : dt;
    if (link->actor != m.actor) {           // another area, another Link: the old model is gone
        end("Link was made again");
        wheel_close();
        pose_forget(link->actor);
        m.actor = link->actor, m.weight = 0;
    }
    bool asked = m.asked, refused = m.refused, other = m.other;
    int picked = m.picked;
    m.asked = m.refused = false, m.picked = -1;
    const char *not_free = busy(link);
    m.may_open = !not_free;                 // so on_input leaves the button to the game when the wheel can't open
    if (asked && !not_free) {               // the wheel can be opened over a dance, to pick another
        if (m.phase == WAITING || m.phase == LOADING)
            end("the wheel is opened again");
        wheel_open();
    } else if (not_free && (asked || refused || wheel_is_open())) {
        if (asked)
            m.eaten = 0;                    // it began in this very frame: the game gets the button after all
        wheel_close(), refuse(not_free);
    }
    if (picked >= 0)
        choose(picked);
    if (m.phase == WAITING) {
        const char *why = other ? 0 : not_free;
        if (!why && speed(link) > 1.0f)
            why = "he is moving";
        if (other) {
            end("the player does something else");
        } else if (!why && m.weight <= 0 && pack_ready()) {
            m.with_song = items[MUSIC].value && items[VOLUME].value > 0 && !music_failed();
            m.song = pack_fetch(m.chosen, m.with_song), m.phase = LOADING, m.wait = 5;
        } else if (why && (m.wait -= dt) <= 0) {
            end(why), refuse(why);
        }
    } else if (m.phase == LOADING) {
        const char *why = other ? "the player does something else" : not_free;
        if (why)
            end(why);
        else if (pack_ready())
            begin(link);
        else if ((m.wait -= dt) <= 0)
            end("the SD card is too slow"), refuse("the SD card doesn't answer");
    } else if (m.phase == DANCING) {
        const char *why = over(link, not_free), *taken = why ? 0 : pose_take(link->actor);     // also finds his model again if it was rebuilt
        if (why || taken)
            end(why ? why : taken);
    }
    m.other = false;
    bool dancing = m.phase == DANCING;
    if (!dancing && m.weight <= 0) {
        pose_show(0, 0);
        pose_release(link->actor);
        return;
    }
    float step = dt / (dancing ? FADE_IN : -FADE_OUT);
    m.weight = m.weight + step > 1 ? 1 : m.weight + step < 0 ? 0 : m.weight + step;
    m.danced += dt;
    go_on(dt);
    int a, b;
    float mix;
    if (dancing && !clip_at((float)m.t, &a, &b, &mix))
        end("it is over");
    pose_show((float)m.t, m.weight * m.weight * (3 - 2 * m.weight));
    details(dt);
}

static void on_frame(void *user) {
    (void)user;
    music_beat();
    music_volume(items[MUSIC].value ? items[VOLUME].value : 0);
    if (m.since_move < 1000 && ++m.since_move == QUIET_FRAMES + 1) {
        wheel_close();
        m.asked = m.refused = m.may_open = false, m.picked = -1;
        if (m.phase != IDLE || m.weight > 0) {
            end("the game is paused or loading");
            m.weight = 0, m.tick = 0;
            pose_show(0, 0);
        }
    }
}

// ---- buttons ----
static bool pushed(int32_t x, int32_t y) { return size_of((float)x) > STICK || size_of((float)y) > STICK; }
static float since(uint64_t tick) { return (float)(os_tick() - tick) * tick_seconds; }

static void on_input(KaeInput *seen, const KaeInput *real, void *user) {
    (void)user;
    if (!real->connected || (real->controller != 0 && real->controller != 0x20))
        return;
    uint64_t combo = items[OPEN].binding & 0xFFFF, down = real->buttons & 0xFFFF;
    bool held = kae_binding_held(&items[OPEN]), by_buttons = combo && (real->buttons & combo) == combo, menu = kae_menu_open();
    m.eaten &= down, m.still_down &= down;
    if (wheel_is_open()) {                  // everything is the wheel's
        if (!held || menu || down & KAE_B) {
            if (!held && !menu && !(down & KAE_B))
                m.picked = wheel_picked();
            wheel_close();
            m.eaten = m.still_down = down, m.stick_from = os_tick() | 1;
        } else {
            if (down & KAE_R & ~combo && !m.page_held)
                wheel_page();
            wheel_point(real->lx, real->ly), wheel_point(real->rx, real->ry);
        }
        m.page_held = (down & KAE_R) != 0, m.was_held = held;
        if (!menu)
            seen->buttons = 0, seen->lx = seen->ly = seen->rx = seen->ry = 0;
        return;
    }
    // not when it is part of something bigger (R + D-pad down), or when another mod has taken it (a menu of its own)
    bool alone = !by_buttons || (!(down & ~combo) && (seen->buttons & combo) == combo);
    if (held && !m.was_held && alone && !menu && m.since_move <= QUIET_FRAMES) {
        if (m.may_open)
            m.asked = true, m.still_down = down, m.eaten |= by_buttons ? combo : 0, m.part_from = 0;
        else
            m.refused = true;               // the button stays the game's: it may be moving a choice in a talk
    }
    m.was_held = held;
    // the stick that chose is still pushed: Link gets it when it has been let go, or after a second
    bool fresh_pick = m.stick_from && since(m.stick_from) < 1, still_pushed = fresh_pick && pushed(real->lx, real->ly);
    if (fresh_pick && pushed(real->rx, real->ry))
        seen->rx = seen->ry = 0, seen->buttons &= ~(uint64_t)(KAE_RS_LEFT | KAE_RS_UP | KAE_RS_RIGHT | KAE_RS_DOWN);
    else if (!still_pushed)
        m.stick_from = 0;
    uint64_t fresh = down & ~m.still_down & ~(uint64_t)CAMERA, hide = m.eaten;
    // one button of the combination while he dances: the other one may be on its way
    if (m.phase == DANCING && fresh && !(fresh & ~combo) && !held) {
        m.part_from = m.part_from ? m.part_from : os_tick() | 1;
        if (since(m.part_from) < 0.25f)
            hide |= fresh, fresh = 0;
    } else if (m.part_from) {
        m.other |= !held, m.part_from = 0;
    }
    if (fresh || (!still_pushed && pushed(real->lx, real->ly)))
        m.other = true;
    if (menu)
        return;
    seen->buttons &= ~hide;
    if (still_pushed)
        seen->lx = seen->ly = 0, seen->buttons &= ~(uint64_t)(KAE_LS_LEFT | KAE_LS_UP | KAE_LS_RIGHT | KAE_LS_DOWN);
}

// ---- start ----
// Longshot, the PC port, always gives the same two "random" numbers. It runs 1.1.1 too, but asking for the SD card stops the game there.
static bool on_longshot(void) {
    uint64_t v[2];
    for (uint64_t i = 0; i < 2; i++) {
        register uint64_t x0 __asm__("x0");
        register uint64_t x1 __asm__("x1") = 11;        // svcGetInfo: RandomEntropy
        register uint64_t x2 __asm__("x2") = 0;
        register uint64_t x3 __asm__("x3") = i;
        __asm__ volatile("svc #0x29" : "=r"(x0), "+r"(x1), "+r"(x2), "+r"(x3) : : "x4", "x5", "x6", "x7", KAE_SVC_CHANGES);
        if ((uint32_t)x0)
            return false;
        v[i] = x1;
    }
    return v[0] == 0x5A3C9E1F0B7D2468 && v[1] == (0x5A3C9E1F0B7D2468 ^ 0x9E3779B97F4A7C15);
}

static int start(void) {
    if (on_longshot()) {
        KAE_LOG("emotes: this is Longshot, where the mod can't read its files yet: doing nothing");
        return 2;
    }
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
    if (!wheel_start() || !pack_start()) {
        KAE_LOG("emotes: no wheel without drawing and the SD card: doing nothing");
        return 2;
    }
    music_start();
    if (kae_settings("Emotes", items, ITEMS) != KAE_OK)
        KAE_LOG("emotes: Core refused the settings page: D-pad down and the usual volume it is");
    KAE_LOG("emotes " VERSION ": ready, hold D-pad down for the wheel");
    return 0;
}

KAE_MOD("kabosune.emotes", VERSION, start, 0);
