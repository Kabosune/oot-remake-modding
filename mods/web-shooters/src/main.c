// SPDX-License-Identifier: GPL-3.0-only
// Web Shooters on KaeGae Core: Spider-Man's web shooters with Fortnite's way of swinging, for Link.
// A port of dreddsy's GTA-6-Webshooters (https://github.com/dreddsy/GTA-6-Webshooters, commit 59bf974, GPL-3.0).
//
// This file joins the parts (web.h). Each frame of the game:
//   input        the buttons, sticks, keyboard and mouse, once; hides from the game what is the mod's
//   player_move  one step of the swing core with Link, last frame's camera and the rays; then Link is moved, turned
//                and given his speed, his pose is made, and the webs and sounds get their tick. All rays are cast here,
//                on the game's thread, and only here is it sure that Link exists
//   (the game)   works out his model; the pose goes onto his bones just before that (anim.c)
//   view         the swing camera on top of the game's
//   draw         the debug overlay, on the render thread, from a copy of the core's answer (strand.c draws the webs itself)
// While they are off almost none of this runs: the buttons are looked at, and player_move returns at once.
#include "game.h"

#define VERSION "0.1.2"

enum { QUIET_FRAMES = 3 };         // frames without Link's movement update: the game is paused or loading
enum { POSE_OUT = 60 };            // frames the poses get to blend out: the longest blend is far shorter
enum { SETTLE = 200 };             // frames after taking off until nothing is left to do: threads on the wall stay for 150
enum { REPORT_S = 10 };            // seconds between two lines about the frame rate and our share of it

static struct {
    bool strand, sound, anim, view;     // parts that started
    bool hook;                          // the hookshot stands in for the webs: the last tick's answer
    int since_move, since_view, read;   // frames; read: this frame's controller was read
    uint64_t tick;
    void *actor;
    // input
    float stick_x, stick_y;
    bool fire;
    unsigned pressed;                   // WEB_IN_ bits that wait for the next step
    // the camera as the game (and First Person) has it
    bool have_view;
    V3 eye, f, r, u;
    float fovy;
    // Link
    bool holding, was_holding;
    V3 last_vel;
    const char *busy;
    WebMode mode;
    int pose_left;                      // frames his pose still has to blend out before his model is the game's again; 0: it is
    // how his model keeps up with him: measured, because the files don't say when the game works it out
    V3 put[2];                          // where this mod put him: [0] in this frame, [1] in the one before
    int lag;                            // how many frames his model is behind that: 1 in the game (seen in its log), learned from it
    uint32_t posed, posed_view;         // web_anim_count at the last player_move, and by the camera after it
    float model_gap, hand_gap;          // metres: his model from where it was expected; his right hand from where the web was drawn from
    int per_frame, before_camera;       // how often his model was worked out last frame, and how often before the camera
    float lost;                         // seconds with nothing under him
    int look_down;
    float step_us, log_wait;
    int settle;                         // frames there is still something to do though they are off
    int bad;
} m = { .since_move = 1000, .since_view = 1000, .lag = 1 };

// What the frames and this mod's part of them took, for a line every REPORT_S seconds
static struct {
    uint64_t start, last, longest;
    int frames, steps;                  // steps: frames in which more than a look at the buttons was done
    uint32_t own, most_own;             // ours by the start of this frame, all events; the most in one frame
    uint32_t rays, most_rays, rects;
    uint32_t before[WEB_T_COUNT];
} stat;
static uint32_t spent[WEB_T_COUNT];     // clock ticks; they may wrap, only differences count

static WebOut out;                      // the core's answer, the game's thread only
static WebOut shown[3];                 // copies for the other threads; the newest is shown[newest]
static V3 hands[2];                     // for the webs, the game's thread only
static const WebOut NOTHING = { .mode = WEB_OFF, .clip = -1 };
static volatile int newest;

static const char *const MODES[] = { "off", "ready", "swing", "air", "skid" };
static const char *mode_name(WebMode mode) { return (unsigned)mode < 5 ? MODES[mode] : "?"; }

static bool ok1(float v) { return v > -1e6f && v < 1e6f; }
static bool ok3(V3 v) { return ok1(v.x) && ok1(v.y) && ok1(v.z); }
static float length(V3 v) { return web_sqrt(v.x * v.x + v.y * v.y + v.z * v.z); }

void web_spent(int account, uint64_t start) { __atomic_fetch_add(&spent[account], (uint32_t)(web_ticks() - start), __ATOMIC_RELAXED); }
static uint32_t spent_on(int account) { return __atomic_load_n(&spent[account], __ATOMIC_RELAXED); }

static void publish(void) {
    int next = (newest + 1) % 3;
    shown[next] = out;
    __atomic_store_n(&newest, next, __ATOMIC_RELEASE);
}

static void let_go(const char *why) {
    if (m.holding || m.mode > WEB_READY)
        web_log("web shooters: let go: %s", why);
    web_core_reset();
    game_forget();
    out = NOTHING;
    m.holding = m.was_holding = false, m.mode = WEB_OFF, m.lost = 0;
    publish();
}

// ---- frame ----
// Answers "is it this mod?" from a log alone, so it is there while they are off too.
static void report(uint64_t now) {
    uint32_t own = 0;
    for (int i = 0; i < WEB_T_EVENTS; i++)
        own += spent_on(i);
    if (stat.start) {
        uint64_t took = now - stat.last;
        stat.longest = took > stat.longest ? took : stat.longest;
        stat.most_own = own - stat.own > stat.most_own ? own - stat.own : stat.most_own;
        stat.frames++;
    }
    stat.own = own, stat.last = now;
    float seconds = web_seconds(now - stat.start);
    if (stat.start && seconds < REPORT_S)
        return;
    if (stat.start && stat.frames) {
        float n = (float)stat.frames, us[WEB_T_COUNT], all = 0;
        for (int i = 0; i < WEB_T_COUNT; i++) {
            us[i] = web_seconds(spent_on(i) - stat.before[i]) * 1e6f / n;
            all += i < WEB_T_EVENTS ? us[i] : 0;
        }
        float frame_us = seconds * 1e6f / n;
        web_log("web shooters: %.0f s, %s, at work in %d of %d frames: %.1f ms a frame, longest %.0f; ours %.3f ms (%.2f %%), longest %.2f; %.1f rays, most %d; %.0f rectangles",
                seconds, mode_name(m.mode), stat.steps, stat.frames, frame_us / 1000, web_seconds(stat.longest) * 1000, all / 1000, all * 100 / frame_us,
                web_seconds(stat.most_own) * 1000, (float)stat.rays / n, (int)stat.most_rays, (float)(web_rects - stat.rects) / n);
        web_log("web shooters: ours, us a frame: frame %.1f, input %.1f, move %.1f (swing %.1f with rays %.1f, pose %.1f, webs %.1f, sound %.1f), model %.1f, view %.1f, draw %.1f",
                us[WEB_T_FRAME], us[WEB_T_INPUT], us[WEB_T_MOVE], us[WEB_T_CORE], us[WEB_T_RAYS], us[WEB_T_POSE], us[WEB_T_WEBS], us[WEB_T_SOUND],
                us[WEB_T_MODEL], us[WEB_T_VIEW], us[WEB_T_DRAW]);
    }
    stat.start = now, stat.longest = 0, stat.frames = stat.steps = 0, stat.most_own = 0, stat.rays = stat.most_rays = 0, stat.rects = web_rects;
    for (int i = 0; i < WEB_T_COUNT; i++)
        stat.before[i] = spent_on(i);
}

static void on_frame(void *user) {
    (void)user;
    uint64_t start = web_ticks();
    report(start);
    m.read = 0;
    if (m.since_view < 1000)
        m.since_view++;
    if (m.since_move < 1000 && ++m.since_move == QUIET_FRAMES + 1) {
        // paused or loading: nothing is drawn or heard, and the swing waits. If Link comes back as another actor it is over
        m.tick = 0, m.pressed = 0;
        if (m.strand && m.settle)
            web_strand_draw(&NOTHING, hands);
        if (m.sound && m.settle)
            web_sound_tick(&NOTHING, 0);
    }
    web_spent(WEB_T_FRAME, start);
}

// ---- input ----
static float stick(int32_t raw) {
    float v = (float)raw / 32767.0f, a = v < 0 ? -v : v;
    a = a < 0.1f ? 0 : (a - 0.1f) / 0.9f;
    return v < 0 ? (a > 1 ? -1 : -a) : (a > 1 ? 1 : a);
}

static void on_input(KaeInput *seen, const KaeInput *real, void *user) {
    (void)user;
    uint64_t start = web_ticks();
    bool live = m.since_move <= QUIET_FRAMES;
    if (!m.read && real->connected && (real->controller == 0 || real->controller == 0x20)) {
        m.read = 1;
        settings_read_keys(!kae_menu_open(), m.mode != WEB_OFF);
        unsigned now = settings_pressed(seen, real);
        m.fire = now & WEB_IN_FIRE;     // in a pause too: a web is still held if the button is
        if (live)
            m.pressed |= now & ~(unsigned)WEB_IN_FIRE;
        m.stick_x = stick(real->lx), m.stick_y = stick(real->ly);
    }
    settings_hide(seen, real, live && m.mode != WEB_OFF, live && m.holding);
    web_spent(WEB_T_INPUT, start);
}

// ---- Link ----
static void say_changes(void) {
    if (out.mode != m.mode)
        web_log("web shooters: %s -> %s at %.1f %.1f %.1f, speed %.1f", mode_name(m.mode), mode_name(out.mode), out.holds_link ? out.pos.x : m.eye.x,
                out.holds_link ? out.pos.y : m.eye.y, out.holds_link ? out.pos.z : m.eye.z, length(out.vel));
    m.mode = out.mode;
    static const struct { uint32_t bit; const char *what; } EVENTS[] = {
        { WEB_EV_EQUIP, "put on" }, { WEB_EV_UNEQUIP, "taken off" }, { WEB_EV_CANNOT, "nothing to hold on to, or too soon" },
        { WEB_EV_SWING_START, "a web holds" }, { WEB_EV_LAND, "landed" }, { WEB_EV_HIT, "hit something" },
    };
    for (unsigned i = 0; i < sizeof EVENTS / sizeof *EVENTS; i++)
        if (out.events & EVENTS[i].bit)
            web_log("web shooters: %s", EVENTS[i].what);
    if (out.events & WEB_EV_SWING_START)
        web_log("web shooters: web from %.1f %.1f %.1f to %.1f %.1f %.1f, aimed at %.1f m, layer %d, material %d, actor %d", out.strand[0].from.x,
                out.strand[0].from.y, out.strand[0].from.z, out.strand[0].to.x, out.strand[0].to.y, out.strand[0].to.z,
                ray_stats.web.hit.dist, ray_stats.web.layer, ray_stats.web.material, ray_stats.web.hit.actor != 0);
}

// Flying off the edge of a map: nothing below him for 3 seconds. The game's own fall and void-out take over.
static bool off_the_map(V3 pos, float dt) {
    if (!m.holding || !game_parts.rays) {
        m.lost = 0;
        return false;
    }
    if (++m.look_down >= 10) {
        m.look_down = 0;
        WebHit h;
        if (web_ray((V3){ pos.x, pos.y + 1, pos.z }, (V3){ pos.x, pos.y - 300, pos.z }, WEB_RAY_SOLID, &h))
            m.lost = 0;
        else if (m.lost <= 0)
            m.lost = 0.001f;
    }
    if (m.lost > 0)
        m.lost += dt;
    return m.lost > 3;
}

static void hold(const KaePlayer *link, V3 now, float dt) {
    float to[3] = { out.pos.x, out.pos.y, out.pos.z }, still[3] = { 0, 0, 0 };   // he stays upright: his pose does the leaning
    V3 gap = { to[0] - now.x, to[1] - now.y, to[2] - now.z };
    if (settings_move_by_velocity() && length(gap) < 3) {
        float v[3] = { gap.x / dt, gap.y / dt, gap.z / dt };
        kae_player_set_velocity(link, v);
    } else {
        kae_player_move(link, to);
        kae_player_set_velocity(link, still);   // the place already has this frame's way in it
    }
    if (settings_turn())
        game_turn(out.fwd);
}

static float apart(V3 a, V3 b) { return length((V3){ a.x - b.x, a.y - b.y, a.z - b.z }); }

// His pose, from the first frame the web shooters are on until it has blended out after they are taken off. Before and after that
// his model is the game's alone, its function table included.
static void pose(const KaePlayer *link) {
    bool on = settings_poses(), worn = on && out.mode != WEB_OFF;
    V3 before[2] = { m.put[0], m.put[1] };
    m.put[1] = m.put[0], m.put[0] = out.pos;
    if (!m.anim)
        return;
    uint32_t count = web_anim_count();
    m.per_frame = (int)(count - m.posed), m.before_camera = (int)(m.posed_view - m.posed), m.posed = m.posed_view = count;
    V3 root, hand;
    if (web_anim_root(&root) && web_anim_hand(0, &hand)) {
        // his model is from the frame before this one: is it where he was put then, or still a frame further back?
        float at[2] = { apart(root, before[0]), apart(root, before[1]) };
        if (m.was_holding && apart(before[0], before[1]) > 0.05f)
            m.lag = at[1] < at[0];
        m.model_gap = at[m.lag], m.hand_gap = apart(hand, hands[0]);
    }
    if (worn)
        m.pose_left = POSE_OUT;
    if (!m.pose_left)
        return;
    if (ok3(m.eye))
        web_anim_camera(m.eye);
    web_anim_minimal(settings_minimal());
    web_anim_apply((uint64_t)(uintptr_t)link->actor, on ? &out : &NOTHING);
    if (!worn && !--m.pose_left)
        web_anim_release((uint64_t)(uintptr_t)link->actor);
}

// Where the game will draw him in this frame. It draws his model where he was put a frame ago, and its camera, his shadow and what
// he carries go with that; so the webs, hands and cuffs go there too, instead of pushing the model ahead of the rest.
static V3 seen_at(void) { return m.holding ? m.put[m.lag] : out.pos; }

static void place_hands(V3 at) {
    V3 root;
    bool posed = m.anim && web_anim_root(&root) && ok3(root);
    for (int i = 0; i < 2; i++) {
        V3 hand;
        if (posed && web_anim_hand(i, &hand) && ok3(hand)) {   // from his last pose
            hands[i] = (V3){ hand.x + at.x - root.x, hand.y + at.y - root.y, hand.z + at.z - root.z };
        } else {   // about where a raised hand is
            float side = i ? -0.25f : 0.25f;
            hands[i] = (V3){ at.x + m.r.x * side, at.y + 0.95f * game_body_height(), at.z + m.r.z * side };
        }
    }
}

static void step(const KaePlayer *link, uint64_t now) {
    // off, nothing asked for and nothing left to fade: this is all
    if (m.mode == WEB_OFF && !m.settle && !m.pose_left && !m.holding && !web_hook_busy() && !(m.pressed & (WEB_IN_TOGGLE | WEB_IN_CAMERA)) && m.actor == link->actor) {
        m.since_move = 0, m.tick = now, m.pressed = 0;
        return;
    }
    game_link(link);
    const char *rebuilt = 0;
    if (m.actor != link->actor) {   // another area: the core lets go of him in this step, and the web shooters stay on
        if (m.actor)
            rebuilt = "Link was made again (another area)", game_forget();
        m.actor = link->actor;
        m.holding = false;
    }
    m.since_move = 0;
    float dt = m.tick ? web_seconds(now - m.tick) : 1.0f / 60;
    m.tick = now;
    if (dt < 1e-4f)
        return;                                 // called twice in a frame
    dt = dt > 0.5f ? 0.5f : dt;
    stat.steps++;
    game_rays_begin();
    if (!m.have_view) {
        pose(link);
        return;
    }

    V3 pos = { link->position[0], link->position[1], link->position[2] };
    float v[3];
    kae_player_velocity(link, v);
    if (!ok3(pos)) {
        pose(link);
        return;
    }
    const char *busy = rebuilt ? rebuilt : m.since_view > 30 ? "no gameplay camera" : game_busy();
    if (!busy && off_the_map(pos, dt))
        busy = "off the map";
    if (busy != m.busy && (m.mode != WEB_OFF || m.pressed & WEB_IN_TOGGLE))
        web_log("web shooters: %s%s", busy ? "not now: " : "Link is free again", busy ? busy : "");
    m.busy = busy;

    WebIn in = {
        .dt = dt, .pos = pos, .vel = m.holding ? m.last_vel : (V3){ v[0], v[1], v[2] }, .fwd = game_facing(), .body_h = game_body_height(),
        .cam_pos = m.eye, .cam_f = m.f, .cam_r = m.r, .cam_u = m.u, .cam_fov = m.fovy, .stick_x = m.stick_x, .stick_y = m.stick_y,
        .fire_held = m.fire, .jump_pressed = m.pressed & WEB_IN_JUMP, .toggle_pressed = m.pressed & WEB_IN_TOGGLE,
        .camera_toggle_pressed = m.pressed & WEB_IN_CAMERA, .allowed = !busy,
    };
    m.pressed = 0;
    uint64_t part = web_ticks();
    web_core_step(&in, &out);
    web_spent(WEB_T_CORE, part);
    if (settings_minimal())
        out.strand[0].hand = out.strand[1].hand = 0;   // one hand on every web, so it starts at that one
    if (!ok3(out.pos) || !ok3(out.vel) || !ok3(out.fwd) || !ok3(out.up)) {
        if (!m.bad++)
            web_log("web shooters: the swing core's answer has no usable numbers");
        let_go("bad numbers");
        pose(link);
        return;
    }
    if (busy)
        out.holds_link = false;                 // whatever the core says: he is the game's now
    m.was_holding = m.holding, m.holding = out.holds_link;
    if (m.holding) {
        hold(link, pos, dt);
        m.last_vel = out.vel;
    } else if (m.was_holding) {
        // His own again. A game that has started something with him (an event, water) sets his speed itself
        float speed[3] = { out.vel.x, out.vel.y, out.vel.z };
        if (!busy)
            kae_player_set_velocity(link, speed);
        if (settings_turn())
            game_turn(game_facing());
    }
    if (m.holding || out.safe_fall)
        game_clear_fall();
    say_changes();
    if (m.hook)
        web_hook_one_hand(&out);
    part = web_ticks();
    pose(link);
    web_spent(WEB_T_POSE, part);
    part = web_ticks();
    V3 at = seen_at();
    place_hands(at);
    bool hook = web_hook_tick(&out, link->actor, at, dt, m.anim && settings_poses() && settings_webs(), settings_volume() > 0);
    if (hook != m.hook)
        web_log("web shooters: %s", hook ? "the hookshot instead of webs" : "webs, not the hookshot");
    m.hook = web_no_cuffs = hook;
    if (m.strand) {
        static WebOut look;
        look = out, look.pos = at;
        if (!settings_webs())                   // the marker, dust and cuffs have their own switches
            look.strand[0].on = look.strand[1].on = false;
        if (hook) {                             // his chain is a model of the game; the marker stays away while it is out, as with a web
            look.aim_ok &= !look.strand[0].on || look.strand[0].loose;
            look.strand[0].on = look.strand[1].on = false;
        }
        web_strand_draw(&look, hands);
    }
    web_spent(WEB_T_WEBS, part);
    part = web_ticks();
    if (m.sound)
    {
        static WebOut heard;
        heard = out;
        if (hook && web_hook_sounds())          // the chain is heard instead; wind, landings and the rest stay
            heard.events &= ~(uint32_t)(WEB_EV_FIRE | WEB_EV_SWING_START | WEB_EV_RELEASE), heard.loop_rope = 0;
        web_sound_tick(&heard, settings_volume());
    }
    web_spent(WEB_T_SOUND, part);
    if (out.mode != WEB_OFF || out.safe_fall || out.cam_on)
        m.settle = SETTLE;
    else if (m.settle)
        m.settle--;
    stat.rays += (uint32_t)ray_stats.count, stat.most_rays = (uint32_t)ray_stats.count > stat.most_rays ? (uint32_t)ray_stats.count : stat.most_rays;
    __atomic_fetch_add(&spent[WEB_T_RAYS], (uint32_t)ray_stats.ticks, __ATOMIC_RELAXED);
    m.step_us = web_seconds(web_ticks() - now) * 1e6f;
    m.log_wait -= dt;
    if (m.holding && settings_details() && m.log_wait <= 0) {
        m.log_wait = 0.5f;
        web_log("web shooters: %s %.1f %.1f %.1f (game %.1f %.1f %.1f) speed %.1f up %.1f clip %d, %d rays %.0f us, step %.0f us, dt %.1f ms, ground %d",
                mode_name(out.mode), out.pos.x, out.pos.y, out.pos.z, pos.x, pos.y, pos.z, length(out.vel), out.vel.y, out.clip,
                ray_stats.count, web_seconds(ray_stats.ticks) * 1e6f, m.step_us, dt * 1000, game_grounded());
        web_log("web shooters: his model: worked out %d times a frame, %d before the camera; %d frames behind him, %.2f m from there; hand %.2f m from the web's start",
                m.per_frame, m.before_camera, m.lag, m.model_gap, m.hand_gap);
    }
    publish();
}

static void on_player_move(const KaePlayer *link, void *user) {
    (void)user;
    uint64_t start = web_ticks();
    step(link, start);
    web_spent(WEB_T_MOVE, start);
}

// ---- camera ----
static void on_view(KaeView *view, void *user) {
    (void)user;
    uint64_t start = web_ticks();
    float *a = view->matrix;
    m.eye = (V3){ -(a[0] * a[3] + a[4] * a[7] + a[8] * a[11]), -(a[1] * a[3] + a[5] * a[7] + a[9] * a[11]),
                  -(a[2] * a[3] + a[6] * a[7] + a[10] * a[11]) };
    m.r = (V3){ a[0], a[1], a[2] }, m.u = (V3){ a[4], a[5], a[6] }, m.f = (V3){ -a[8], -a[9], -a[10] };
    m.fovy = view->fovy > 0.05f ? view->fovy : 0.87f;   // Core can't read it: the game's usual 50 degrees
    m.have_view = ok3(m.eye) && ok3(m.f);
    m.since_view = 0;
    const WebOut *o = &shown[__atomic_load_n(&newest, __ATOMIC_ACQUIRE)];
    if (m.since_move <= QUIET_FRAMES && o->cam_on && ok3(o->cam_offset)) {
        V3 eye = { m.eye.x + o->cam_offset.x, m.eye.y + o->cam_offset.y, m.eye.z + o->cam_offset.z };
        for (int i = 0; i < 3; i++)
            a[i * 4 + 3] = -(a[i * 4] * eye.x + a[i * 4 + 1] * eye.y + a[i * 4 + 2] * eye.z);
        float fov = view->fovy + o->cam_fov;            // like the offset, something to add
        if (view->fovy > 0 && fov > 0.1f && fov < 2.6f)
            view->fovy = fov;
    }
    m.posed_view = web_anim_count();
    web_spent(WEB_T_VIEW, start);
}

// ---- drawing ----
static void overlay(const WebOut *o) {
    static char text[640];
    int n = 0;
#define LINE(...) do { if (n < (int)sizeof text - 1) n += snprintf_(text + n, sizeof text - (size_t)n, __VA_ARGS__); } while (0)
    extern int snprintf_(char *, size_t, const char *, ...) __asm__("snprintf");
    LINE("web shooters " VERSION ": %s%s%s\n", mode_name(o->mode), o->holds_link ? ", holds Link" : "", o->safe_fall ? ", safe fall" : "");
    LINE("speed %.1f m/s, up %.1f, web %.1f m\n", (double)length(o->vel), (double)o->vel.y, o->strand[0].on
         ? (double)length((V3){ o->strand[0].to.x - o->strand[0].from.x, o->strand[0].to.y - o->strand[0].from.y, o->strand[0].to.z - o->strand[0].from.z }) : 0.0);
    LINE("aim %s, last ray %s %.1f m, layer %d, material %d%s\n", o->aim_ok ? "ok" : "none", ray_stats.hit ? "hit" : "missed",
         (double)ray_stats.last.dist, ray_stats.layer, ray_stats.material, ray_stats.last.actor ? ", an actor" : "");
    LINE("%d rays %.0f us, step %.0f us\n", ray_stats.count, (double)web_seconds(ray_stats.ticks) * 1e6, (double)m.step_us);
    LINE("Link: %s\n", m.busy ? m.busy : "free");
    LINE("model: %d a frame, %d before the camera, %d frames behind and %.2f m; hand %.2f m from the web\n", m.per_frame, m.before_camera, m.lag,
         (double)m.model_gap, (double)m.hand_gap);
    LINE("off:%s%s%s%s%s%s%s%s", game_parts.rays ? "" : " rays", m.strand ? "" : " webs", m.sound ? "" : " sound", m.anim ? "" : " poses",
         game_parts.turn ? "" : " turning", game_parts.falls ? "" : " fall damage", game_parts.events ? "" : " events", game_parts.riding ? "" : " riding");
#undef LINE
    kae_draw_rect(12, 12, kae_text_width(1, text) + 16, kae_text_height(1, text) + 12, 0x101418);
    kae_draw_text(20, 18, 1, 0xE8F0F8, text);
}

static void on_draw(const KaeFrame *frame, void *user) {
    (void)frame, (void)user;
    const WebOut *o = &shown[__atomic_load_n(&newest, __ATOMIC_ACQUIRE)];
    if (!settings_overlay())
        return;
    uint64_t start = web_ticks();
    overlay(o);
    web_spent(WEB_T_DRAW, start);
}

// ---- start ----
static int start(void) {
    web_log("web shooters " VERSION " on game %s", kae_game_version());
    out.clip = -1;
    for (int i = 0; i < 3; i++)
        shown[i] = out;
    if (!game_start())
        return 2;
    if (kae_on_player_move(on_player_move, 0, 0) != KAE_OK || kae_on_view(on_view, 0, 5) != KAE_OK) {
        // view priority 5: after First Person (0), before FPV Drone (10)
        web_log("web shooters: Core has no player_move or view event here: doing nothing");
        return 2;
    }
    if (kae_on_frame(on_frame, 0, 0) != KAE_OK || kae_on_input(on_input, 0, 20) != KAE_OK)   // after the mods that hide buttons
        return 2;
    web_core_reset();
    m.strand = web_strand_init();
    web_log("web shooters: webs %s", m.strand ? "ready" : "OFF");
    m.sound = web_sound_init();
    web_log("web shooters: sounds %s", m.sound ? "ready" : "OFF");
    m.anim = web_anim_init();
    web_log("web shooters: poses %s", m.anim ? "ready" : "OFF, the game's own animations");
    web_log("web shooters: hookshot look %s", web_hook_init() ? "ready" : "OFF: always webs");
    if (kae_on_draw(on_draw, 0, 0) != KAE_OK)
        web_log("web shooters: Core can't draw here: no overlay");
    if (!settings_start())
        web_log("web shooters: Core refused the settings page: everything at its default");
    web_log("web shooters: started, L + D-pad right or F8 puts them on");
    return 0;
}

KAE_MOD("kabosune.web-shooters", VERSION, start, 0);
