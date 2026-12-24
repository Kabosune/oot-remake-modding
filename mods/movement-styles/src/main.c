// SPDX-License-Identifier: GPL-3.0-only
// Movement Styles on KaeGae Core: the movement of Quake, bunny hopping, Apex Legends and more for Link, from portable-mods.
//
// This file joins the parts. Each frame of the game:
//   input        the buttons, stick, keyboard and mouse wheel, once; hides from the game what is the mod's
//   player_move  one step of the core (move.c) with Link, last frame's camera and the rays; then Link is moved. All rays are cast here,
//                on the game's thread, and only here is it sure that Link exists
//   view         reads the camera, changes nothing
//   draw         the readout, the aim dot and the grapple's rope, on the render thread, from a copy
// While it is off almost none of this runs: the buttons are looked at, and player_move returns at once.
#include "game.h"

#define VERSION "0.2.1"
int snprintf(char *out, size_t size, const char *format, ...);

enum { QUIET_FRAMES = 3 };         // frames without Link's movement update: the game is paused or loading
enum { SHOT_READS = 4 };           // reads after a press another mod took: it may have taken Link with it, and the sticks don't show it yet
static const float NOTICE_S = 5;   // how long the screen says that the jump button is another one
enum { OPTION_STEPS = 64 };        // steps between two looks at the game's option for the jump button
enum { REPORT_S = 10 };            // seconds between two lines about the frame rate and our share of it
enum { TOUCHES = KEY_JUMP | KEY_CROUCH | KEY_SPECIAL };
_Static_assert(KEY_JUMP == MV_TOUCH_JUMP && KEY_CROUCH == MV_TOUCH_CROUCH && KEY_SPECIAL == MV_TOUCH_SPECIAL, "touches");

static struct {
    bool on, holding;
    int since_move, since_view, read;   // frames; read: this frame's controller was read
    uint64_t tick;
    void *actor;
    // input
    unsigned held, pressed;             // KEY_ bits: down now; pressed since the last step
    int taps;
    float stick_x, stick_y;
    bool foreign;                       // another mod keeps the controls from the game, so Link is its
    bool only_shot;                     // no more than its button so far: maybe it shot at nothing
    float shot_ago;                     // seconds since he was let go for that
    // the camera, after every other mod's changes
    bool have_view;
    V3 eye, r, u, f;
    float fovy;
    V3 put_last;                        // where the mod itself last put him
    V3 put, last_vel;                   // where he was put a frame ago: there the game draws him now
    const char *busy;
    float lost;                         // seconds with nothing under him
    int look_down;
    int bad;
    int look_option, swapped;
    bool jump_moved;                    // the second jump button is the one, as far as the player was told
    float notice;                       // seconds the screen still says so
    bool jump_theirs;                   // the game saw the newest jump press too
} m = { .since_move = 1000, .since_view = 1000, .swapped = -2 };

static struct {                         // for the line every REPORT_S seconds
    uint64_t start, last, longest;
    uint32_t own;                       // clock ticks of ours, all events; differences only
    int frames, held;
    uint32_t rays, most_rays;
    float top;
} stat;
static uint32_t spent;

typedef struct {
    MvOut out;
    bool shows;
    const char *jump;                   // the notice: this button jumps now
    V3 hand, eye, r, u, f;
    float fovy;
} Scene;
static Scene scenes[3];                 // the newest is scenes[newest]
static volatile int newest;

static const char *const MODES[] = { "off", "ready", "ground", "air", "slide", "dash", "climb", "grapple" };

static bool ok1(float v) { return v > -1e6f && v < 1e6f; }
static bool ok3(V3 v) { return ok1(v.x) && ok1(v.y) && ok1(v.z); }
static float dot(V3 a, V3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static V3 minus(V3 a, V3 b) { return (V3){ a.x - b.x, a.y - b.y, a.z - b.z }; }
static float length(V3 v) { return mv_sqrt(dot(v, v)); }
static void took(uint64_t since) { __atomic_fetch_add(&spent, (uint32_t)(mv_ticks() - since), __ATOMIC_RELAXED); }

static void publish(const MvOut *out, bool shows) {
    int next = (newest + 1) % 3;
    Scene *s = &scenes[next];
    *s = (Scene){ .shows = shows, .eye = m.eye, .r = m.r, .u = m.u, .f = m.f, .fovy = m.fovy };
    if (out)
        s->out = *out;
    s->jump = m.notice > 0 ? settings_jump_name() : 0;
    s->hand = (V3){ m.put.x + m.r.x * 0.25f, m.put.y + 0.65f * game_body_height(), m.put.z + m.r.z * 0.25f };
    __atomic_store_n(&newest, next, __ATOMIC_RELEASE);
}

// ---- frame ----
static void report(uint64_t now) {
    uint32_t own = __atomic_load_n(&spent, __ATOMIC_RELAXED);
    if (stat.start) {
        stat.longest = now - stat.last > stat.longest ? now - stat.last : stat.longest;
        stat.frames++;
    }
    stat.last = now;
    float seconds = mv_seconds(now - stat.start);
    if (stat.start && seconds < REPORT_S)
        return;
    if (stat.start && stat.frames && m.on) {    // nothing to say while it is off
        float n = (float)stat.frames, ours = mv_seconds(own - stat.own) * 1000 / n;
        mv_log("movement: %.0f s, %s, moved Link in %d of %d frames: %.1f ms a frame, longest %.0f; ours %.3f ms; %.1f rays, most %d; top speed %.1f m/s",
               (double)seconds, settings_style_name(), stat.held, stat.frames, (double)(seconds * 1000 / n), (double)(mv_seconds(stat.longest) * 1000),
               (double)ours, (double)((float)stat.rays / n), (int)stat.most_rays, (double)stat.top);
    }
    stat.start = now, stat.longest = 0, stat.own = own, stat.frames = stat.held = 0, stat.rays = stat.most_rays = 0, stat.top = 0;
}

static void on_frame(void *user) {
    (void)user;
    uint64_t start = mv_ticks();
    report(start);
    m.read = 0;
    if (m.since_view < 1000)
        m.since_view++;
    if (m.since_move < 1000 && ++m.since_move == QUIET_FRAMES + 1) {    // paused or loading: his movement waits
        m.tick = 0, m.pressed = 0, m.taps = 0;
        if (scenes[newest].shows)
            publish(0, false);
    }
    took(start);
}

// ---- input ----
static float stick(int32_t raw) {
    float v = (float)raw / 32767.0f, a = v < 0 ? -v : v;
    a = a < 0.1f ? 0 : (a - 0.1f) / 0.9f;
    return v < 0 ? (a > 1 ? -1 : -a) : (a > 1 ? 1 : a);
}

// A mod that flies Link or a camera with these controls (Web Shooters, FPV Drone) hides them from the game before this mod looks. Then he is
// that mod's, until something the player does reaches the game again. A mod that only keeps one button (Web Shooters while no web holds) has that
// button, not Link: the stick still reaches the game.
static void look_for_others(const KaeInput *seen, const KaeInput *real) {
    int big = 32767 * 3 / 10, small = 32767 / 50;
#define FAR(v, limit) ((v) > (limit) || (v) < -(limit))
    bool pushed = FAR(real->lx, big) || FAR(real->ly, big), gone = !FAR(seen->lx, small) && !FAR(seen->ly, small);
#undef FAR
    uint64_t buttons = real->buttons & 0xFFFF & ~(KAE_PLUS | KAE_MINUS), dpad = KAE_LEFT | KAE_UP | KAE_RIGHT | KAE_DOWN;
    if (buttons & dpad)                         // a combination that switches something
        buttons &= ~(dpad | KAE_L);
    uint64_t hidden = buttons & ~seen->buttons, reaches = buttons & seen->buttons & ~(uint64_t)(KAE_L3 | KAE_R3);   // R3 is the camera's, web or not
    bool was = m.foreign;
    static int shot;
    shot = hidden ? shot + 1 : 0;
    if ((pushed && gone) || (shot && shot <= SHOT_READS))
        m.only_shot = (m.only_shot || !was) && !(pushed && gone), m.foreign = true;
    else if (pushed || reaches)
        m.foreign = false;
    else if (hidden)
        m.foreign = true;
    if (m.on && m.foreign && !was)
        mv_log("movement: another mod has the controls");
}

static void on_input(KaeInput *seen, const KaeInput *real, void *user) {
    (void)user;
    uint64_t start = mv_ticks();
    bool live = m.since_move <= QUIET_FRAMES;
    static bool targeting;
    bool jump = false;
    if (!m.read && real->connected && (real->controller == 0 || real->controller == 0x20)) {
        m.read = 1;
        bool menu = kae_menu_open();
        settings_read_keys(!menu);
        bool his_own = !m.foreign;              // before this press
        if (!menu)
            look_for_others(seen, real);
        unsigned was = m.held, now = menu ? 0 : settings_held(seen, real, his_own);
        if (menu)
            was = ~0u;                          // what is held while the menu closes was not pressed for this mod
        else if (live)
            jump = now & ~was & KEY_JUMP, m.pressed |= now & ~was;
        if (now & KEY_WHEEL_DOWN && live)
            m.pressed |= KEY_JUMP;
        if (now & KEY_WHEEL_UP && live)
            m.taps++;
        m.held = menu ? ~0u : now;
        targeting = now & KEY_TARGET;
        m.stick_x = stick(real->lx), m.stick_y = stick(real->ly);
    }
    // his buttons are the style's while he is free; busy with something else (a talk, a ladder), all of them are the game's
    settings_hide(seen, real, m.on && live, m.on && live && !m.foreign && !m.busy && (!targeting || m.holding), m.holding, targeting);
    if (jump)
        m.jump_theirs = settings_jump_seen(seen);
    took(start);
}

// ---- Link ----
// Off the edge of a map: nothing below him for 3 seconds. The game's own fall and void-out take over, and it keeps him until there
// is something under him again.
static bool off_the_map(V3 pos, float dt) {
    if (!m.holding && m.lost <= 3) {
        m.lost = 0;
        return false;
    }
    if (++m.look_down >= 10) {
        m.look_down = 0;
        MvHit h;
        if (mv_ray((V3){ pos.x, pos.y + 1, pos.z }, (V3){ pos.x, pos.y - 300, pos.z }, MV_RAY_SOLID, &h))
            m.lost = 0;
        else if (m.lost <= 0)
            m.lost = 0.001f;
    }
    if (m.lost > 0)
        m.lost += dt;
    return m.lost > 3;
}

// What the game can only do while it moves him itself: swimming and ladders
static const char *game_s_turn(V3 pos) {
    static bool water, ladder;
    water = game_deep_water(pos, water);
    float push = mv_sqrt(m.stick_x * m.stick_x + m.stick_y * m.stick_y), flat = mv_sqrt(m.f.x * m.f.x + m.f.z * m.f.z);
    ladder = false;
    if (!water && push > 0.3f && flat > 0.02f) {                // where the stick points, seen from the camera
        float fx = m.f.x / flat, fz = m.f.z / flat;
        V3 way = { (fx * m.stick_y - fz * m.stick_x) / push, 0, (fz * m.stick_y + fx * m.stick_x) / push };
        ladder = game_ladder(pos, way, 1.2f);
    }
    if (!water && !ladder && !m.holding && game_moves_him())
        return "a jump or climb of the game's";
    return water ? "deep water" : ladder ? "a ladder" : 0;
}

static void hold(const KaePlayer *link, const MvOut *out, V3 now, float dt) {
    float to[3] = { out->pos.x, out->pos.y, out->pos.z }, still[3] = { 0, 0, 0 };
    V3 gap = minus(out->pos, now);
    if (settings_move_by_velocity() && length(gap) < 3) {
        float v[3] = { gap.x / dt, gap.y / dt, gap.z / dt };
        kae_player_set_velocity(link, v);
    } else {
        kae_player_move(link, to);
        kae_player_set_velocity(link, still);   // the place already has this frame's way in it
    }
    if (out->turn && settings_turn())
        game_turn(out->face);
}

static void step(const KaePlayer *link, uint64_t now) {
    if (--m.look_option < 0) {
        m.look_option = OPTION_STEPS;
        int swapped = game_jump_swapped();
        if (swapped != m.swapped)
            mv_log("movement: the game jumps with %s%s", swapped == 1 ? "B" : "X", swapped < 0 ? " (its option can't be read)" : swapped ? " (Swap Jump Controls)" : "");
        m.swapped = swapped;
        settings_game_buttons(swapped == 1);
    }
    unsigned hit = m.pressed | settings_asked();
    int taps = m.taps;
    m.pressed = 0, m.taps = 0;
    if (hit & KEY_TOGGLE) {
        m.on = !m.on;
        m.notice = m.on && m.jump_moved && settings_jump_moved() ? NOTICE_S : 0;    // tell it again at every switching on
        mv_log("movement: %s, %s", m.on ? "on" : "off", settings_style_name());
    } else if (m.on && hit & KEY_STYLE) {
        mv_log("movement: style %s", settings_next_style());
    }
    m.since_move = 0;
    if (!m.on && !m.holding) {                  // off: this is all
        m.tick = now, m.actor = link->actor, m.busy = 0, m.lost = 0;
        if (scenes[newest].shows)
            publish(0, false);
        return;
    }
    float dt = m.tick ? mv_seconds(now - m.tick) : 1.0f / 60;
    if (dt < 1e-4f) {                           // called twice in a frame
        m.pressed |= hit & ~(unsigned)(KEY_TOGGLE | KEY_STYLE), m.taps += taps;
        return;
    }
    m.tick = now;
    m.notice -= m.notice > 0 ? dt : 0;
    if (m.on && m.jump_moved != settings_jump_moved()) {
        m.jump_moved = !m.jump_moved, m.notice = NOTICE_S;
        mv_log("movement: %s jumps now%s", settings_jump_name(), m.jump_moved ? ": another mod has the jump button" : " again");
    }
    dt = dt > 0.5f ? 0.5f : dt;
    game_link(link);
    game_rays_begin();
    const char *busy = 0;
    if (m.actor != link->actor) {
        if (m.actor)
            busy = "Link was made again (another area)", game_forget();
        m.actor = link->actor;
    }
    V3 pos = { link->position[0], link->position[1], link->position[2] };
    float v[3] = { 0, 0, 0 };
    kae_player_velocity(link, v);
    if (!ok3(pos))
        return;
    busy = busy ? busy : m.foreign ? "another mod has the controls" : !m.have_view || m.since_view > 30 ? "no gameplay camera" : !game_parts.rays ? "no rays" : game_busy();
    if (!busy && off_the_map(pos, dt))
        busy = "off the map";
    busy = busy ? busy : game_s_turn(pos);
    if (busy != m.busy)
        mv_log("movement: %s%s", busy ? "not now: " : "Link is free again", busy ? busy : "");
    m.busy = busy;

    // it shot at nothing: he goes on with the speed he had, not with what the game made of him in these few frames
    m.shot_ago = m.holding ? 0 : m.shot_ago + dt;
    bool go_on = !m.holding && !busy && m.only_shot && m.shot_ago < 0.25f && length(minus(pos, m.put_last)) < 1.5f;
    if (go_on || m.shot_ago >= 0.25f)
        m.only_shot = m.only_shot && m.foreign;
    bool keys = m.held & KEY_WALK && (m.stick_x != 0 || m.stick_y != 0);
    MvIn in = {
        .dt = dt, .pos = pos, .vel = m.holding || go_on ? m.last_vel : (V3){ v[0], v[1], v[2] }, .body_h = game_body_height(), .cam_pos = m.eye, .cam_f = m.f,
        .stick_x = m.stick_x, .stick_y = m.stick_y, .keys = keys, .jump = m.held & KEY_JUMP && m.held != ~0u, .crouch = m.held & KEY_CROUCH && m.held != ~0u,
        .special = m.held & KEY_SPECIAL && m.held != ~0u, .pressed = hit & TOUCHES, .jump_theirs = m.jump_theirs, .taps = taps, .act = m.held & KEY_ACT, .target = m.held & KEY_TARGET,
        .on = m.on, .busy = busy,
    };
    static MvOut out;
    mv_step(&in, &out);
    if (!ok3(out.pos) || !ok3(out.vel) || !ok3(out.face)) {
        if (!m.bad++)
            mv_log("movement: the core's answer has no usable numbers");
        mv_reset();
        out = (MvOut){ .mode = MV_READY, .stamina = -1 };
    }
    m.holding = out.holds;
    if (out.holds) {
        hold(link, &out, pos, dt);
        m.last_vel = out.vel, m.put_last = out.pos;
        stat.held++;
    } else if (out.let_go && (!busy || m.foreign)) {    // a game that has started something with him sets his speed itself; a web flies on with it
        float speed[3] = { out.vel.x, out.vel.y, out.vel.z };
        kae_player_set_velocity(link, speed);
    }
    if (out.light || (out.holds && !settings_fall_damage()))
        game_clear_fall();
    publish(&out, m.on);
    m.put = out.holds ? out.pos : pos;
    stat.top = out.speed > stat.top ? out.speed : stat.top;
    stat.rays += (uint32_t)ray_stats.count, stat.most_rays = (uint32_t)ray_stats.count > stat.most_rays ? (uint32_t)ray_stats.count : stat.most_rays;
}

static void on_player_move(const KaePlayer *link, void *user) {
    (void)user;
    uint64_t start = mv_ticks();
    step(link, start);
    took(start);
}

// ---- camera ----
static void on_view(KaeView *view, void *user) {
    (void)user;
    const float *a = view->matrix;
    m.eye = (V3){ -(a[0] * a[3] + a[4] * a[7] + a[8] * a[11]), -(a[1] * a[3] + a[5] * a[7] + a[9] * a[11]),
                  -(a[2] * a[3] + a[6] * a[7] + a[10] * a[11]) };
    m.r = (V3){ a[0], a[1], a[2] }, m.u = (V3){ a[4], a[5], a[6] }, m.f = (V3){ -a[8], -a[9], -a[10] };
    m.fovy = view->fovy > 0.05f ? view->fovy : 0.87f;   // Core can't read it: the game's usual 50 degrees
    m.have_view = ok3(m.eye) && ok3(m.f);
    m.since_view = 0;
}

// ---- drawing ----
static void rope(const Scene *s, int w, int h) {
    float half = s->fovy / 2, tan = half + half * half * half / 3 + 2 * half * half * half * half * half / 15, focal = (float)h / 2 / tan;
    V3 a = minus(s->hand, s->eye), b = minus(s->out.hook, s->eye), d = minus(b, a);
    float za = dot(a, s->f), zd = dot(d, s->f), len = length(d);
    // even steps on the picture, not in the world: near the hand a metre is most of it
    float from = za < 0.2f ? (zd > 0 ? (0.2f - za) / zd : 1) : 0, zb = za + zd;
    if (from >= 1 || zb < 0.2f || len < 0.01f)
        return;
    za = za + zd * from;
    enum { STEPS = 160 };
    for (int i = 0; i <= STEPS; i++) {
        float t = (float)i / STEPS, z = 1 / ((1 - t) / za + t / zb), k = from + (1 - from) * (zb - za > 0.01f || za - zb > 0.01f ? (z - za) / (zb - za) : t);
        V3 p = { a.x + d.x * k, a.y + d.y * k, a.z + d.z * k };
        float x = (float)w / 2 + dot(p, s->r) / z * focal, y = (float)h / 2 - dot(p, s->u) / z * focal;
        int wide = (int)(0.05f * focal / z);
        wide = wide < 3 ? 3 : wide > 14 ? 14 : wide;
        if (x > 0 && y > 0 && x < (float)w && y < (float)h)
            kae_draw_rect((int)x - wide / 2, (int)y - wide / 2, wide, wide, i % 8 < 4 ? 0xD8DCE4 : 0x9AA2B0);
    }
}

static void on_draw(const KaeFrame *frame, void *user) {
    (void)user;
    const Scene *s = &scenes[__atomic_load_n(&newest, __ATOMIC_ACQUIRE)];
    if (!s->shows)
        return;
    uint64_t start = mv_ticks();
    int w = frame->width, h = frame->height, scale = h >= 2000 ? 4 : h >= 1000 ? 2 : 1, what = settings_readout();
    const MvOut *o = &s->out;
    if (o->rope)
        rope(s, w, h);
    if (o->aim && o->holds) {
        int size = 3 * scale;
        kae_draw_rect(w / 2 - size / 2 - scale, h / 2 - size / 2 - scale, size + 2 * scale, size + 2 * scale, 0x101418);
        kae_draw_rect(w / 2 - size / 2, h / 2 - size / 2, size, size, o->aim == 2 ? 0x60E080 : 0x808890);
    }
    if (s->jump) {
        char text[80];
        snprintf(text, sizeof text, "Movement Styles: %s jumps now", s->jump);
        int wide = kae_text_width(scale, text), x = w / 2 - wide / 2, y = h / 6;
        kae_draw_rect(x - 6 * scale, y - 3 * scale, wide + 12 * scale, kae_text_height(scale, text) + 6 * scale, 0x101418);
        kae_draw_text(x, y, scale, 0xFFE08A, text);
    }
    if (what && o->holds) {
        char text[200];
        int n = snprintf(text, sizeof text, "%.1f m/s", (double)o->speed);
        if (what == 2) {
            n += snprintf(text + n, sizeof text - (size_t)n, "\n%s, %s\ntop %.1f, %d hops", settings_style_name(), MODES[o->mode], (double)o->top, o->hops);
            if (o->stamina >= 0)
                snprintf(text + n, sizeof text - (size_t)n, ", %.1f dashes", (double)o->stamina);
        }
        int wide = kae_text_width(scale, text), x = w / 2 - wide / 2, y = h * 4 / 5;
        kae_draw_rect(x - 6 * scale, y - 3 * scale, wide + 12 * scale, kae_text_height(scale, text) + 6 * scale, 0x101418);
        kae_draw_text(x, y, scale, 0xE8F0F8, text);
    }
    took(start);
}

// ---- start ----
static int start(void) {
    mv_log("movement styles " VERSION " on game %s", kae_game_version());
    if (!game_start())
        return 2;
    // before Web Shooters' (0): what is his when both have him in one frame is then theirs
    if (kae_on_player_move(on_player_move, 0, -10) != KAE_OK || kae_on_view(on_view, 0, 20) != KAE_OK) {
        mv_log("movement: Core has no player_move or view event here: doing nothing");
        return 2;
    }
    if (kae_on_frame(on_frame, 0, 0) != KAE_OK || kae_on_input(on_input, 0, 30) != KAE_OK)     // after every mod that hides buttons
        return 2;
    if (kae_on_draw(on_draw, 0, 0) != KAE_OK)
        mv_log("movement: Core can't draw here: no readout");
    if (!settings_start())
        mv_log("movement: Core refused the settings page: everything at its default");
    mv_reset();
    mv_log("movement: started, L + D-pad down or F3 switches it on");
    return 0;
}

KAE_MOD("kabosune.movement-styles", VERSION, start, 0);
