// SPDX-License-Identifier: GPL-3.0-only
// The movement core (mods/movement-styles/src/move.c) in fake places, next to portable-mods' solver run the way its own tests run it.
// Built and started by tests/test_movement_styles.py; the argument names the group of checks.
#include <math.h>
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "move.h"

// ---- a world of convex solids ----
typedef struct { V3 n[6]; float d[6]; uint64_t actor; } Solid;
static Solid solids[64];
static int n_solids;
static long rays;
static V3 cart;             // the actor's place
static bool cart_there;

static float dot3(V3 a, V3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static Solid *box(float x0, float y0, float z0, float x1, float y1, float z1) {
    Solid *s = &solids[n_solids++];
    *s = (Solid){ { { 1, 0, 0 }, { -1, 0, 0 }, { 0, 1, 0 }, { 0, -1, 0 }, { 0, 0, 1 }, { 0, 0, -1 } }, { x1, -x0, y1, -y0, z1, -z0 }, 0 };
    return s;
}
static void ramp(float x0, float x1, float z_low, float z_high, float low, float high) {    // its top goes up from low to high
    Solid *s = box(x0, fminf(low, high) - 20, fminf(z_low, z_high), x1, 0, fmaxf(z_low, z_high));
    float nz = -(high - low) / (z_high - z_low), l = hypotf(1, nz);
    s->n[2] = (V3){ 0, 1 / l, nz / l }, s->d[2] = (low + nz * z_low) / l;
}
bool mv_ray(V3 a, V3 b, int kind, MvHit *hit) {
    (void)kind;
    rays++;
    float best = 1;
    V3 w = { b.x - a.x, b.y - a.y, b.z - a.z }, n = { 0, 0, 0 };
    uint64_t who = 0;
    bool any = false;
    for (int i = 0; i < n_solids; i++) {
        const Solid *s = &solids[i];
        float t0 = 0, t1 = 1;
        int in = -1;
        bool ok = true;
        for (int k = 0; k < 6 && ok; k++) {
            float speed = dot3(s->n[k], w), over = dot3(s->n[k], a) - s->d[k];
            if (fabsf(speed) < 1e-9f) { ok = over <= 0; continue; }
            float t = -over / speed;
            if (speed < 0) { if (t > t0) t0 = t, in = k; } else if (t < t1) t1 = t;
            ok = t0 <= t1;
        }
        if (ok && in >= 0 && t0 < best) best = t0, n = s->n[in], who = s->actor, any = true;
    }
    if (any)
        *hit = (MvHit){ { a.x + w.x * best, a.y + w.y * best, a.z + w.z * best }, n, best * sqrtf(dot3(w, w)), who };
    return any;
}
bool mv_actor_to_world(uint64_t a, V3 l, V3 *w) { *w = (V3){ l.x + cart.x, l.y + cart.y, l.z + cart.z }; return a == 7 && cart_there; }
bool mv_actor_to_local(uint64_t a, V3 w, V3 *l) { *l = (V3){ w.x - cart.x, w.y - cart.y, w.z - cart.z }; return a == 7 && cart_there; }
static bool inside(V3 p, float margin) {
    for (int i = 0; i < n_solids; i++) {
        bool in = true;
        for (int k = 0; k < 6 && in; k++) in = dot3(solids[i].n[k], p) < solids[i].d[k] - margin;
        if (in) return true;
    }
    return false;
}
static char logged[200000];
static bool loud;
void mv_log(const char *f, ...) {
    char line[256];
    va_list a;
    va_start(a, f), vsnprintf(line, sizeof line, f, a), va_end(a);
    if (loud) printf("    %s\n", line);
    if (strlen(logged) + strlen(line) + 2 < sizeof logged) strcat(strcat(logged, line), "\n");
}
static int said(const char *what) { int n = 0; for (char *p = logged; (p = strstr(p, what)); p++) n++; return n; }

static int bad;
#define CHECK(ok, ...) do { if (!(ok)) { bad++; printf("FAILED line %d: ", __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

// ---- a Link with a camera ----
static MvIn in;
static MvOut out;
static float yaw, now;      // yaw in portable-mods' sense: 0 = along -z here, + = to the left
static void clear(void) { n_solids = 0, rays = 0, logged[0] = 0, cart_there = false, box(-900, -5, -900, 900, 0, 900); }
static void begin(int style, V3 at) {
    mv_tune = (MvTune){ .style = style, .size = 1, .top = 60, .glide_help = 0.08f, .auto_hop = -1, .jump = 1, .strafe_help = false, .stick_taps = false,
                        .climb = true, .grapple = true, .fall_damage = true, .details = true };
    memset(&in, 0, sizeof in), memset(&out, 0, sizeof out);
    in.pos = at, in.body_h = 1.8f, in.on = true, yaw = now = 0, logged[0] = 0;
    mv_reset();
}
static void frame(float dt) {
    in.dt = dt, now += dt;
    in.cam_f = (V3){ -sinf(yaw), 0, -cosf(yaw) };
    in.cam_pos = (V3){ in.pos.x + 4 * sinf(yaw), in.pos.y + 1.6f, in.pos.z + 4 * cosf(yaw) };
    mv_step(&in, &out);
    in.pressed = 0, in.taps = 0;
    if (out.holds) in.pos = out.pos, in.vel = (V3){ 0, 0, 0 };
    if (out.let_go) in.vel = out.vel;
}
static float across(V3 v) { return hypotf(v.x, v.z); }

// ---- the same keys for both, as a function of time ----
typedef struct { float f, r, yaw; bool jump, crouch, dash; } Keys;
static Keys script(int style, float t) {
    Keys k = { 0 };
    if (t < 1) { k.f = 1; return k; }
    float u = t - 1;
    k.jump = true;
    if (style == QM_PRESET_APEX_LEGENDS || style == QM_PRESET_DEADLOCK) k.jump = fmodf(u, 0.1f) < 0.05f;
    k.crouch = style == QM_PRESET_APEX_LEGENDS && u < 0.05f + 1.0f && t > 0.9f;
    k.dash = style == QM_PRESET_DEADLOCK && fmodf(u, 1.5f) > 0.7f && fmodf(u, 1.5f) < 0.75f;
    float side = fmodf(u, 1.6f) < 0.8f ? 1 : -1, w = fmodf(u, 0.8f);
    float rate = style <= QM_PRESET_QUAKE_CPMA ? 0.9f : 1.8f;
    k.r = side;
    k.f = style == QM_PRESET_QUAKE_VQ3 ? 1 : 0;
    k.yaw = -side * rate * (w - 0.4f);
    return k;
}

// portable-mods' solver on a flat floor, stepped as in its own test_qm_physics.c
static qm_state_t reference(int style, float seconds, float speeds[], int every) {
    qm_params_t p;
    qm_state_t s;
    qm_preset_defaults((qm_preset_id_t)style, &p);
    p.jump_buffer_sec = fmaxf(p.jump_buffer_sec, 0.25f), p.coyote_time_sec = fmaxf(p.coyote_time_sec, 0.15f);   // the mod's only change to its numbers
    qm_state_init(&s, &p);
    Keys was = { 0 };
    bool ground = true;
    int n = (int)(seconds * 120 + 0.5f);
    for (int i = 0; i < n; i++) {
        Keys k = script(style, ((float)i + 0.5f) / 120), y = script(style, (float)(i + 1) / 120 - 1e-5f);
        qm_input_t q = { .dt_sec = MV_TICK, .wish_forward = k.f, .wish_right = k.r, .cam_yaw_rad = y.yaw, .jump_held = k.jump, .jump_pressed = k.jump && !was.jump,
                         .crouch_held = k.crouch, .crouch_pressed = k.crouch && !was.crouch, .dash_pressed = k.dash && !was.dash, .on_ground = ground,
                         .slope_normal = { 0, 0, 1 }, .move_press = -1 };
        qm_step(&p, &q, &s, &s);
        ground = s.pos[2] <= 0.02f && s.vel[2] <= 0.25f;
        if (ground) s.pos[2] = 0, s.vel[2] = fmaxf(s.vel[2], 0);
        was = k;
        if (speeds && i % every == every - 1) speeds[i / every] = qm_horiz_speed(s.vel);
    }
    return s;
}
static void ours(int style, float seconds, float fps, bool uneven, float *peak) {
    begin(style, (V3){ 0, 0, 0 });
    Keys was = { 0 };
    float t = 0;
    uint32_t r = 7;
    *peak = 0;
    while (t < seconds - 1e-4f) {
        r = r * 1664525u + 1013904223u;
        float dt = uneven ? (0.6f + 0.8f * (float)(r >> 16) / 65536) / fps : 1 / fps;
        if (t + dt > seconds) dt = seconds - t;
        Keys k = script(style, t + 0.5f / 120), y = script(style, t + dt - 1e-5f);
        in.stick_x = k.r, in.stick_y = k.f, in.jump = k.jump, in.crouch = k.crouch, in.special = k.dash;
        in.pressed = (k.jump && !was.jump ? MV_TOUCH_JUMP : 0) | (k.crouch && !was.crouch ? MV_TOUCH_CROUCH : 0) | (k.dash && !was.dash ? MV_TOUCH_SPECIAL : 0);
        yaw = y.yaw;
        frame(dt), t += dt, was = k;
        *peak = fmaxf(*peak, out.speed);
    }
}

static void compare(void) {
    static const float FPS[] = { 20, 30, 60, 120, 144, 240 };
    printf("against portable-mods' solver, 5 s of the same keys: speed at the end (m/s) and place (m)\n");
    printf("  %-14s %18s", "", "original, 120 Hz");
    for (int i = 0; i < 6; i++) printf(" %8.0f fps", (double)FPS[i]);
    printf("   uneven 45\n");
    for (int style = 0; style < QM_PRESET_COUNT; style++) {
        clear();
        qm_state_t s = reference(style, 5, 0, 1);
        float want = qm_horiz_speed(s.vel), peak;
        printf("  %-14s %6.2f (peak %5.2f)", qm_preset_name((qm_preset_id_t)style), (double)want, (double)s.peak_speed);
        for (int i = 0; i < 7; i++) {
            ours(style, 5, i < 6 ? FPS[i] : 45, i == 6, &peak);
            float gap = hypotf(in.pos.x - s.pos[0], -in.pos.z - s.pos[1]), off = fabsf(out.speed - want);
            printf("  %5.2f/%3.1f", (double)out.speed, (double)gap);
            CHECK(out.holds, "%s: he isn't held at the end", qm_preset_name((qm_preset_id_t)style));
            if (i < 6 && FPS[i] == 120) CHECK(off < 0.05f && gap < 0.3f, "%s at the original's own rate: %.3f m/s, %.2f m off", qm_preset_name((qm_preset_id_t)style), (double)off, (double)gap);
            CHECK(off < 0.06f * want + 0.1f && gap < (i < 6 ? 1.2f : 3.5f), "%s, run %d: %.2f m/s and %.2f m off", qm_preset_name((qm_preset_id_t)style), i, (double)off, (double)gap);
        }
        printf("\n");
        CHECK(s.peak_speed > 1.05f * mv_params()->max_speed, "%s: the script gains nothing, so it compares nothing", qm_preset_name((qm_preset_id_t)style));
    }
}

// portable-mods' sandbox test (apex_movement_test.cpp), its scripts and the numbers in its APEX_INTEGRATION.md, section 5
static bool in_frame(double ev, double a, double b) { return ev >= a - 1e-9 && ev < b - 1e-9; }
static void sandbox(void) {
    static const int FPS[] = { 30, 60, 120, 144, 240 };
    static const float A[5][4] = { { 13.0371f, 3.4851f, 188.4277f, 15.1159f }, { 13.0617f, 3.5924f, 188.5511f, 15.1080f }, { 13.1087f, 3.6147f, 188.5840f, 15.1286f },
                                   { 13.0617f, 3.6036f, 188.5667f, 15.1216f }, { 13.1087f, 3.6147f, 188.5840f, 15.1286f } };
    static const float T[5][2] = { { 88.740f, 10.8134f }, { 87.964f, 10.8529f }, { 87.712f, 10.8564f }, { 87.654f, 10.8550f }, { 87.712f, 10.8564f } };
    clear();
    printf("the sandbox's own tests, its numbers -> ours\n");
    for (int i = 0; i < 5; i++) {
        double dt = 1.0 / FPS[i];
        begin(QM_PRESET_APEX_LEGENDS, (V3){ 8, 0, -175 });
        mv_tune.climb = mv_tune.grapple = false;
        float peak = 0, way = 0;
        V3 was = in.pos;
        for (int f = 0; f < 3 * FPS[i] / 2; f++) {
            double t0 = f * dt, t1 = (f + 1) * dt, tm = 0.5 * (t0 + t1);
            in.stick_y = tm < 0.75, in.stick_x = tm < 0.75 ? 0 : -1;
            in.crouch = tm >= 0.60 && tm < 0.75, in.jump = tm >= 0.75 && tm < 0.85;
            in.pressed = (in.crouch && in_frame(0.60, t0, t1) ? MV_TOUCH_CROUCH : 0) | (tm >= 0.75 && in_frame(0.75, t0, t1) ? MV_TOUCH_JUMP : 0);
            if (tm >= 0.75) yaw = (float)fmin(fmax((t1 - 0.75) / 0.75, 0), 1) * 0.785398163f;
            frame((float)dt);
            peak = fmaxf(peak, out.speed), way += hypotf(in.pos.x - was.x, in.pos.z - was.z), was = in.pos;
        }
        printf("  slide jump + air strafe, %3d fps: peak %.2f -> %.2f m/s, x %.2f -> %.2f, y %.2f -> %.2f, way %.2f -> %.2f m\n", FPS[i], (double)A[i][0], (double)peak,
               (double)A[i][1], (double)in.pos.x, (double)A[i][2], (double)-in.pos.z, (double)A[i][3], (double)way);
        CHECK(fabsf(peak - A[i][0]) < 0.25f && hypotf(in.pos.x - A[i][1], -in.pos.z - A[i][2]) < 0.6f && fabsf(way - A[i][3]) < 0.5f, "too far from the sandbox");
    }
    for (int i = 0; i < 5; i++) {
        double dt = 1.0 / FPS[i];
        begin(QM_PRESET_APEX_LEGENDS, (V3){ 0, 0, 0 });
        mv_tune.climb = mv_tune.grapple = false;
        in.vel = (V3){ 0, 0, -11 };
        for (int f = 0; f < 3 * FPS[i] / 10; f++) {
            double t0 = f * dt, t1 = (f + 1) * dt;
            in.jump = f == 0, in.pressed = f == 0 ? MV_TOUCH_JUMP : 0;
            yaw = (float)fmin(t1 / 0.20, 1) * 1.57079633f;
            for (int k = 1; k <= 10; k++) if (in_frame(0.025 * k, t0, t1)) in.taps++;
            frame((float)dt);
        }
        float turn = atan2f(-out.vel.x, -out.vel.z) * 57.29578f;
        printf("  tap strafe, 10 taps of the wheel, %3d fps: %.1f -> %.1f degrees, %.2f -> %.2f m/s\n", FPS[i], (double)T[i][0], (double)turn, (double)T[i][1], (double)out.speed);
        CHECK(fabsf(turn - T[i][0]) < 8 && fabsf(out.speed - T[i][1]) < 0.4f, "too far from the sandbox");
    }
    for (int i = 0; i < 5; i++) {                               // climb 2.2 m, jump and crouch 5 ms apart in the window: 13.0 m/s along, 4.0 up at every rate
        clear();
        box(-10, 0, -8, 10, 2.2f, -4);
        double dt = 1.0 / FPS[i], at = 0;
        begin(QM_PRESET_APEX_LEGENDS, (V3){ 0, 0, 0 });
        mv_tune.glide_help = 0, mv_tune.grapple = false, in.stick_y = 1;
        float fast = 0, up = 0;
        bool strict = false;
        for (int f = 0; f < 3 * FPS[i]; f++) {
            double t0 = f * dt, t1 = (f + 1) * dt;
            in.jump = !at && t0 > 0.3, in.pressed = in.jump && t0 <= 0.3 + dt ? MV_TOUCH_JUMP : 0;
            if (at && in_frame(at, t0, t1)) in.pressed |= MV_TOUCH_JUMP;
            if (at && in_frame(at + 0.005, t0, t1)) in.pressed |= MV_TOUCH_CROUCH;
            frame((float)dt);
            if (!at && out.mode == MV_CLIMB) at = t1 + (2.2 - in.pos.y) / 4 + 0.20;
            if (!strict && said("superglide")) strict = true, fast = out.speed, up = out.vel.y;
        }
        printf("  superglide without help, %3d fps: 13.00 -> %.2f m/s, up %.2f\n", FPS[i], (double)fast, (double)up);
        CHECK(strict && fabsf(fast - 13) < 0.06f && up > 3.3f && up < 4.01f, "no superglide: %s", logged);
    }
}

// what each style is for, with a controller: a stick swung from side to side, the camera where it is
static void stick(void) {
    printf("with a stick only, jump held, stick 60 degrees to one side and then the other for 6 s: speed\n");
    for (int style = 0; style < QM_PRESET_COUNT; style++) {
        float got[2][3];
        for (int help = 0; help < 2; help++)
            for (int k = 0; k < 3; k++) {
                static const float FPS[] = { 30, 60, 120 };
                clear();
                begin(style, (V3){ 0, 0, 0 });
                mv_tune.strafe_help = help, mv_tune.auto_hop = 1, mv_tune.top = 40, in.stick_y = 1;
                while (now < 1) frame(1 / FPS[k]);
                in.jump = true, in.pressed = MV_TOUCH_JUMP;
                while (now < 7) {
                    float side = fmodf(now, 1.4f) < 0.7f ? 1.047f : -1.047f;
                    in.stick_x = sinf(side), in.stick_y = cosf(side);
                    frame(1 / FPS[k]);
                }
                got[help][k] = out.speed;
            }
        float most = mv_params()->max_speed;
        printf("  %-14s runs at %4.1f; without help %5.2f %5.2f %5.2f, with it %5.2f %5.2f %5.2f m/s (30, 60, 120 fps)\n", qm_preset_name((qm_preset_id_t)style), (double)most,
               (double)got[0][0], (double)got[0][1], (double)got[0][2], (double)got[1][0], (double)got[1][1], (double)got[1][2]);
        CHECK(got[1][0] > most + (style == QM_PRESET_APEX_LEGENDS || style == QM_PRESET_DEADLOCK ? 0.4f : 2) && got[1][0] > got[0][0] - 0.05f, "the help doesn't help");
        CHECK(fabsf(got[1][0] - got[1][2]) < 0.08f * got[1][2], "the help depends on the frame rate");
    }
    // straight on there is nothing to gain, whatever the help does
    clear(), begin(QM_PRESET_HALF_LIFE, (V3){ 0, 0, 0 });
    mv_tune.strafe_help = true, in.stick_y = 1;
    for (int i = 0; i < 60; i++) frame(1 / 60.0f);
    in.jump = true;
    for (int i = 0; i < 400; i++) frame(1 / 60.0f);
    CHECK(fabsf(out.speed - 8.5f) < 0.1f, "straight on he went %.2f m/s", (double)out.speed);
    CHECK(out.hops > 6, "%d hops in a row", out.hops);
    // the player's top speed holds
    begin(QM_PRESET_QUAKE_VQ3, (V3){ 0, 0, 0 });
    mv_tune.strafe_help = true, mv_tune.top = 14, in.jump = true;
    for (int i = 0; i < 900; i++) {
        in.stick_y = 0.5f, in.stick_x = i / 40 % 2 ? 0.87f : -0.87f, frame(1 / 60.0f);
        CHECK(out.speed < 14.05f, "over the top speed: %.2f", (double)out.speed);
    }
    CHECK(out.top > 13.9f, "never got there: %.2f", (double)out.top);
}

static void moves(void) {
    // slide down a hill: faster and faster, on the ground
    clear(), n_solids = 0;
    box(-50, -5, 0, 50, 0, 50), ramp(-50, 50, -60, 0, -20, 0), box(-50, -25, -200, 50, -20, -60);
    begin(QM_PRESET_APEX_LEGENDS, (V3){ 0, 0, 8 });
    in.stick_y = 1;
    for (int i = 0; i < 50; i++) frame(1 / 60.0f);
    in.crouch = true, in.pressed = MV_TOUCH_CROUCH;
    int air = 0, slid = 0;
    float peak = 0;
    for (int i = 0; i < 330; i++) frame(1 / 60.0f), air += out.mode == MV_AIR, slid += out.mode == MV_SLIDE, peak = fmaxf(peak, out.speed);
    printf("downhill slide: up to %.1f m/s, %d frames sliding, %d in the air, %d slides\n", (double)peak, slid, air, said("slide,"));
    CHECK(peak > 13 && peak < 17.2f && slid > 250 && air < 20 && said("slide,") <= 3, "the slide");
    CHECK(fabsf(in.pos.y + 20) < 0.05f, "not at the bottom: %.2f", (double)in.pos.y);
    // wall bounce
    clear(), box(-50, 0, -20, 50, 20, -10);
    begin(QM_PRESET_APEX_LEGENDS, (V3){ 0, 0, 0 });
    mv_tune.climb = false, in.stick_y = 1;
    for (int i = 0; i < 62; i++) frame(1 / 60.0f);
    in.pressed = MV_TOUCH_JUMP, frame(1 / 60.0f);
    for (int i = 0; i < 90 && in.pos.z > -9.4f; i++) frame(1 / 60.0f);
    in.stick_y = -1, in.pressed = MV_TOUCH_JUMP, frame(1 / 60.0f);
    CHECK(said("wall bounce") == 1 && out.vel.z > 5 && out.vel.y > 5, "no wall bounce at %.2f: %.1f %.1f\n%s", (double)in.pos.z, (double)out.vel.z, (double)out.vel.y, logged);
    // climbing: 2.5 m yes, 3.5 m no, a cart (it can move) no; on the ground only with the jump; and never for a child what is too high for him
    for (int c = 0; c < 6; c++) {
        static const struct { float high, body; bool actor, jump, up; } C[] = { { 2.5f, 1.8f, 0, 1, 1 }, { 3.9f + 1.2f, 1.8f, 0, 1, 0 }, { 2.5f, 1.8f, 1, 1, 0 }, { 2.5f, 1.8f, 0, 0, 0 }, { 1.6f, 1.25f, 0, 1, 1 }, { 3.4f, 1.25f, 0, 1, 0 } };
        clear(), box(-10, 0, -20, 10, C[c].high, -5)->actor = C[c].actor ? 7 : 0;
        cart_there = true, cart = (V3){ 0, 0, 0 };
        begin(QM_PRESET_APEX_LEGENDS, (V3){ 0, 0, 0 });
        mv_tune.grapple = false, in.body_h = C[c].body, in.stick_y = 1;
        for (int i = 0; i < 200; i++) in.pressed = C[c].jump && i == 40 ? MV_TOUCH_JUMP : 0, frame(1 / 60.0f);
        CHECK((in.pos.y > C[c].high - 0.05f) == C[c].up, "climbing case %d: at %.2f of %.1f m\n%s", c, (double)in.pos.y, (double)C[c].high, logged);
        CHECK(!inside((V3){ in.pos.x, in.pos.y + 0.5f, in.pos.z }, 0.01f), "climbing case %d: in the wall", c);
    }
    // a controller at 30 frames a second: crouch two frames after the jump still glides, with the help; the third button boosts
    for (int c = 0; c < 2; c++) {
        clear(), box(-10, 0, -9, 10, 2.2f, -5);
        begin(QM_PRESET_APEX_LEGENDS, (V3){ 0, 0, 0 });
        mv_tune.grapple = false, in.stick_y = 1;
        int f = 0, top = 0;
        for (; f < 200 && !said("superglide") && !said("ledge boost"); f++) {
            in.pressed = f == 12 ? MV_TOUCH_JUMP : 0;
            if (!top && in.pos.y > 2.199f) top = f + 6;
            if (top && f == top) in.pressed = c ? MV_TOUCH_SPECIAL : MV_TOUCH_JUMP;
            if (top && !c && f == top + 2) in.pressed = MV_TOUCH_CROUCH;
            frame(1 / 30.0f);
        }
        CHECK(said(c ? "ledge boost, 10.0" : "superglide, 13.0") == 1, "case %d: %s", c, logged);
    }
    // dashes: three, then they have to come back; a jump in the window gets the boost
    clear(), begin(QM_PRESET_DEADLOCK, (V3){ 0, 0, 0 });
    in.stick_y = 1;
    for (int i = 0; i < 40; i++) frame(1 / 60.0f);
    for (int d = 0; d < 5; d++) { in.pressed = MV_TOUCH_SPECIAL, frame(1 / 60.0f); for (int i = 0; i < 24; i++) frame(1 / 60.0f); }
    CHECK(said("dash,") == 3, "%d dashes from 3 in 2 s", said("dash,"));
    for (int i = 0; i < 400; i++) frame(1 / 60.0f);
    in.pressed = MV_TOUCH_SPECIAL, frame(1 / 60.0f);
    for (int i = 0; i < 8; i++) frame(1 / 60.0f);
    in.pressed = MV_TOUCH_JUMP, frame(1 / 60.0f);
    CHECK(said("dash jump") == 1 && out.speed > 14, "no dash jump: %.1f\n%s", (double)out.speed, logged);
    // the grapple: at a tower ahead, pulled up to it, let go, down again
    clear(), box(-3, 0, -30, 3, 30, -20);
    begin(QM_PRESET_APEX_LEGENDS, (V3){ 0, 0, 0 });
    mv_tune.climb = false;
    in.pressed = MV_TOUCH_SPECIAL, in.special = true, frame(1 / 60.0f), in.special = false;
    CHECK(out.holds, "the grapple didn't take him");
    peak = 0;
    bool rope = false;
    for (int i = 0; i < 240; i++) {
        if (i == 30) in.pressed = MV_TOUCH_JUMP;
        frame(1 / 60.0f), peak = fmaxf(peak, out.speed), rope |= out.rope && out.mode == MV_GRAPPLE && fabsf(out.hook.z + 20) < 0.1f;
        CHECK(!inside((V3){ in.pos.x, in.pos.y + 0.9f, in.pos.z }, 0.01f), "pulled into the tower");
    }
    CHECK(said("the grapple holds") == 1 && said("let go") == 1 && peak > 12 && rope && in.pos.y < 0.01f, "the grapple: peak %.1f\n%s", (double)peak, logged);
    printf("moves: slide, wall bounce, climbing, superglide, ledge boost, dashes, dash jump, grapple\n");
}

static void places(void) {
    // stairs of 0.3 m, up and down, and a step of 0.6 m that stops him
    clear();
    for (int i = 0; i < 10; i++) box(-3, 0, -100, 3, 0.3f * (float)(i + 1), -5 - 0.5f * (float)i);
    begin(QM_PRESET_QUAKE_VQ3, (V3){ 0, 0, 0 });
    in.stick_y = 1;
    int air = 0;
    for (int i = 0; i < 120; i++) frame(1 / 60.0f), air += out.mode == MV_AIR;
    CHECK(fabsf(in.pos.y - 3) < 0.01f && !air, "stairs up: %.2f m, %d frames in the air", (double)in.pos.y, air);
    in.stick_y = -1;
    for (int i = 0; i < 170; i++) frame(1 / 60.0f);
    CHECK(fabsf(in.pos.y) < 0.01f && in.pos.z > 0, "stairs down: %.2f", (double)in.pos.y);
    // a slope of 40 degrees carries him, one of 60 doesn't
    for (int c = 0; c < 2; c++) {
        clear(), ramp(-20, 20, -3, -13, 0, c ? 17.3f : 8.4f);
        begin(QM_PRESET_QUAKE_VQ3, (V3){ 0, 0, 0 });
        in.stick_y = 1;
        float high = 0;
        for (int i = 0; i < 80; i++) frame(1 / 60.0f), high = fmaxf(high, in.pos.y);
        CHECK(c ? high < 1.5f : high > 5, "slope %d: got to %.1f m", c, (double)high);
    }
    // a low ceiling stops the jump and not the way
    clear(), box(-50, 2.2f, -100, 50, 3, 100);
    begin(QM_PRESET_HALF_LIFE, (V3){ 0, 0, 0 });
    in.stick_y = 1;
    for (int i = 0; i < 200; i++) { in.jump = i > 40, frame(1 / 60.0f); CHECK(in.pos.y < 0.41f, "through the ceiling: %.2f", (double)in.pos.y); }
    CHECK(out.speed > 8, "stuck to the ceiling: %.1f", (double)out.speed);
    // a platform that moves takes him along
    clear(), n_solids = 0, cart = (V3){ 0, 0, 0 }, cart_there = true;
    begin(QM_PRESET_QUAKE_VQ3, (V3){ 0, 1, 0 });
    in.stick_y = 0.2f;
    for (int i = 0; i < 60; i++) {
        cart.x += 0.05f, n_solids = 0, box(cart.x - 20, 0, -20, cart.x + 20, 1, 20)->actor = 7;
        frame(1 / 60.0f);
    }
    CHECK(fabsf(in.pos.x - 3) < 0.11f, "the platform went 3 m, he %.2f", (double)in.pos.x);
    // chaos: a maze of blocks, every style, random sticks and buttons and frame times; never in a wall, never through the floor
    float fastest = 0;
    long steps = 0, most = 0;
    for (int seed = 0; seed < 60; seed++) {
        clear();
        srand((unsigned)seed + 1);
        for (int i = 0; i < 40; i++) {
            float x = (float)(rand() % 600) / 10 - 30, z = (float)(rand() % 600) / 10 - 30, w = 0.3f + (float)(rand() % 40) / 10, h = (float)(rand() % 60) / 10 + 0.1f;
            if (hypotf(x, z) > 7) box(x - w, 0, z - w, x + w, h, z + w);
        }
        box(-60, 0, -60, -40, 60, 60), box(40, 0, -60, 60, 60, 60), box(-60, 0, -60, 60, 60, -40), box(-60, 0, 40, 60, 60, 60);
        begin(seed % QM_PRESET_COUNT, (V3){ 0, 0, 0 });
        mv_tune.strafe_help = seed & 1, mv_tune.stick_taps = true, in.body_h = seed & 2 ? 1.25f : 1.8f;
        for (int i = 0; i < 1500; i++) {
            if (rand() % 20 == 0) { float a = (float)rand(); in.stick_x = sinf(a), in.stick_y = cosf(a); }
            if (rand() % 30 == 0) yaw = (float)(rand() % 628) / 100 - 3.14f;
            in.jump = rand() % 3, in.crouch = i / 90 & 1;
            in.pressed = (unsigned)(rand() % 12 == 0 ? rand() & 7 : 0);
            long before = rays;
            frame((float)(rand() % 40 + 5) / 1000);
            most = rays - before > most ? rays - before : most, steps++;
            fastest = fmaxf(fastest, out.speed);
            bool in_wall = inside((V3){ in.pos.x, in.pos.y + 0.5f * in.body_h, in.pos.z }, 0.02f);
            CHECK(!in_wall && in.pos.y > -0.01f, "seed %d, frame %d: in a wall or the floor at %.2f %.2f %.2f, mode %d", seed, i, (double)in.pos.x, (double)in.pos.y, (double)in.pos.z, out.mode);
            if (in_wall || in.pos.y < -0.01f) break;
        }
    }
    printf("places: stairs, slopes, a ceiling, a platform, 60 mazes (up to %.0f m/s): never in a wall; %.0f rays a frame, at most %ld\n", (double)fastest, (double)rays / 1500, most);
}

static void manners(void) {
    clear(), box(-50, 0, -20, 50, 4, -10);
    begin(QM_PRESET_HALF_LIFE, (V3){ 0, 0, 0 });
    in.on = false, in.stick_y = 1, in.pressed = 7;
    for (int i = 0; i < 20; i++) { frame(1 / 60.0f); CHECK(!out.holds && !out.let_go && out.mode == MV_OFF, "switched off he was touched"); }
    CHECK(rays == 0, "switched off it cast %ld rays", rays);
    in.on = true, in.stick_y = 0, in.pressed = 0;
    for (int i = 0; i < 20; i++) { frame(1 / 60.0f); CHECK(!out.holds, "standing he was taken"); }
    // walks, stands still: the game's again
    in.stick_y = 1;
    for (int i = 0; i < 20; i++) frame(1 / 60.0f);
    CHECK(out.holds && out.mode == MV_GROUND, "walking he isn't held");
    in.stick_y = 0;
    for (int i = 0; i < 120 && !out.let_go; i++) frame(1 / 60.0f);
    CHECK(out.let_go && said("standing") && across(out.vel) < 0.4f, "not given back when he stands");
    // everything that isn't his
    static const char *const WHY[] = { "swimming", "targeting", "the action button", "off" };
    for (int w = 0; w < 4; w++) {
        begin(QM_PRESET_HALF_LIFE, (V3){ 0, 0, 0 });
        in.stick_x = 1;
        for (int i = 0; i < 40; i++) frame(1 / 60.0f);
        CHECK(out.holds, "not held");
        in.busy = w == 0 ? "swimming" : 0, in.target = w == 1, in.act = w == 2, in.on = w != 3;
        frame(1 / 60.0f);
        CHECK(!out.holds && out.let_go && said(WHY[w]) == 1 && fabsf(out.vel.x - 8.4f) < 0.3f, "%s: he has to be the game's, with his speed (%.1f)", WHY[w], (double)out.vel.x);
        for (int i = 0; i < 5; i++) { frame(1 / 60.0f); CHECK(!out.holds && !out.let_go, "%s: taken again", WHY[w]); }
        in.busy = 0, in.target = in.act = false, in.on = true;
        for (int i = 0; i < 60; i++) frame(1 / 60.0f);
        CHECK(out.holds, "%s: over, but he isn't taken again", WHY[w]);
    }
    // in the air targeting and the action button change nothing until he lands
    begin(QM_PRESET_HALF_LIFE, (V3){ 0, 0, 0 });
    in.stick_x = 1;
    for (int i = 0; i < 40; i++) frame(1 / 60.0f);
    in.pressed = MV_TOUCH_JUMP, frame(1 / 60.0f);
    in.target = true;
    for (int i = 0; i < 20; i++) { frame(1 / 60.0f); CHECK(out.holds, "let go in mid jump"); }
    for (int i = 0; i < 40; i++) frame(1 / 60.0f);
    CHECK(!out.holds && in.pos.y < 0.02f, "targeting: he landed and is still held");
    // a wall in front of him (a door, a block, a ladder): the game's after a moment, until the stick goes elsewhere
    begin(QM_PRESET_HALF_LIFE, (V3){ 0, 0, -8 });
    in.stick_y = 1;
    for (int i = 0; i < 60; i++) frame(1 / 60.0f);
    CHECK(!out.holds && said("at a wall") == 1, "at a wall he is still held");
    in.stick_y = 0, in.stick_x = 1;
    for (int i = 0; i < 5; i++) frame(1 / 60.0f);
    CHECK(out.holds, "along the wall he isn't taken again");
    // the game puts him somewhere else (a warp), or a little away (out of a wall)
    in.pos.x += 50, frame(1 / 60.0f);
    CHECK(!out.holds && !out.let_go && said("the game moved him") == 1, "a warp was undone");
    for (int i = 0; i < 60; i++) frame(1 / 60.0f);
    float x = in.pos.x;
    CHECK(out.holds, "not taken after a warp");
    for (int i = 0; i < 6; i++) in.pos.z = -8, in.pos.x = x, frame(1 / 60.0f);
    CHECK(out.holds && fabsf(in.pos.z + 8) < 0.1f && said("the game put him"), "he went back to where the game had taken him from");
    // wedged in between two walls that slant together: the solver keeps some speed there, but he gets nowhere
    for (int style = 0; style < 4; style++) {
        begin((int[]){ QM_PRESET_HALF_LIFE, QM_PRESET_QUAKE_VQ3, QM_PRESET_APEX_LEGENDS, QM_PRESET_DEADLOCK }[style], (V3){ 40, 0, -2 });
        int solids_before = n_solids;
        for (int i = -1; i < 2; i += 2) {
            Solid *w = box(i < 0 ? 30 : 40, 0, -9, i < 0 ? 40 : 50, 5, -3);
            int k = i < 0 ? 0 : 1;                              // the inner side, turned by 11 degrees around the narrow end
            w->n[k] = (V3){ -i * cosf(0.2f), 0, sinf(0.2f) };
            w->d[k] = dot3(w->n[k], (V3){ 40 + i * 0.1f, 0, -7 });
        }
        in.stick_y = 0.95f, in.stick_x = 0.3f;
        for (int i = 0; i < 90; i++) frame(1 / 60.0f);
        CHECK(!out.holds && said("at a wall") >= 1, "style %d: wedged in at %.2f %.2f and still held", style, (double)in.pos.x, (double)in.pos.z);
        n_solids = solids_before;
    }
    // a pause (no steps), a hitch, a child, another size
    begin(QM_PRESET_HALF_LIFE, (V3){ 0, 0, 0 });
    in.stick_x = 1;
    for (int i = 0; i < 60; i++) frame(1 / 60.0f);
    x = in.pos.x, frame(5);
    CHECK(in.pos.x - x < 8.5f * MV_MAX_TICKS / 120 + 0.1f, "a hitch of 5 s threw him %.1f m", (double)(in.pos.x - x));
    begin(QM_PRESET_HALF_LIFE, (V3){ 0, 0, 0 });
    mv_tune.size = 0.5f, in.stick_x = 1, in.body_h = 1.25f;
    for (int i = 0; i < 120; i++) frame(1 / 60.0f);
    CHECK(fabsf(out.speed - 4.25f) < 0.1f, "half the size: %.2f m/s", (double)out.speed);
    // falls: hopping down a hill is none; after a drop of 8 m the landing is the game's, unless falls don't hurt
    for (int c = 0; c < 2; c++) {
        clear(), n_solids = 0, box(-50, -5, 0, 50, 0, 50), ramp(-50, 50, -60, 0, -20, 0), box(-50, -40, -300, 50, -28, -60);
        begin(QM_PRESET_HALF_LIFE, (V3){ 0, 0, 8 });
        mv_tune.fall_damage = !c, in.stick_y = 1;
        float start = 0, most = 0;
        bool hopping = false;
        for (int i = 0; i < 700; i++) {
            in.jump = i > 40 && in.pos.z > -50;
            frame(1 / 60.0f), hopping |= out.hops > 4;
            if (out.light) start = in.pos.y;
            if (in.pos.z > -59) most = fmaxf(most, start - in.pos.y);
            if (out.let_go) CHECK(in.pos.y > -28.01f && in.pos.y < -26 && out.vel.y < -10 && !out.light, "a hard landing at %.1f, %.1f m/s", (double)in.pos.y, (double)out.vel.y);
            if (!out.holds) in.pos.y = -28, in.vel.y = 0;        // the game lands him
        }
        CHECK(hopping && most < 4, "hopping downhill counts as a fall of %.1f m", (double)most);
        CHECK(said("a hard landing") == !c && out.holds, "falls, case %d: %s", c, logged);
    }
    clear();
    begin(QM_PRESET_HALF_LIFE, (V3){ 0, 0, 0 });
    in.stick_x = 1;
    for (int i = 0; i < 60; i++) frame(1 / 60.0f);
    // another style while he runs
    mv_tune.style = QM_PRESET_QUAKE_VQ3, frame(1 / 60.0f);
    CHECK(out.let_go, "a new style takes effect at once");
    printf("manners: off, standing, walls, targeting, the action button, warps, a hitch, sizes, falls, another style\n");
}

// "cant jump at all easily, link is magnetized to the floor" (KaboWabo, playing 0.1.3): every way a press can come to nothing.
static float ground_at(V3 p) { MvHit h; return mv_ray((V3){ p.x, p.y + 3, p.z }, (V3){ p.x, p.y - 60, p.z }, MV_RAY_SOLID, &h) ? h.pos.y : -999; }
static float rises(float seconds, float *least) {               // the most he is above the ground below him, and the least
    float most = 0, low = 0;
    for (int i = 0; i < (int)(seconds * 60); i++) {
        if (i == 3) in.jump = false;
        frame(1 / 60.0f);
        float up = in.pos.y - ground_at(in.pos);
        most = fmaxf(most, up), low = fminf(low, up);
    }
    if (least) *least = low;
    return most;
}
static void press(void) { in.jump = true, in.pressed |= MV_TOUCH_JUMP; }
static void run_for(float seconds) { for (int i = 0; i < (int)(seconds * 60 + 0.5f); i++) frame(1 / 60.0f); }
static const char *name(int style) { return qm_preset_name((qm_preset_id_t)style); }
static int all_jumps(void) { return said("jump, 1 in") + said("hop, "); }

static void jumps(void) {
    static const float BODY[] = { 1.25f, 1.8f };
    float flat[QM_PRESET_COUNT];
    printf("jumps: height over the ground (m) from standing, then running up 10, 20, 30, 40 degrees and down 20\n");
    for (int style = 0; style < QM_PRESET_COUNT; style++) {
        for (int b = 0; b < 2; b++) {                           // standing still, a tap
            clear(), begin(style, (V3){ 0, 0, 0 }), in.body_h = BODY[b];
            run_for(0.3f);
            CHECK(!out.holds, "he stands");
            press(), flat[style] = rises(1.5f, 0);
            CHECK(flat[style] > 0.9f, "%s: a jump from standing is %.2f m high", name(style), (double)flat[style]);
        }
        printf("  %-16s %.2f |", name(style), (double)flat[style]);
        for (int d = 0; d < 5; d++) {
            float deg = d < 4 ? 10.0f * (float)(d + 1) : -20, low, side = d < 4 ? 0 : 73;
            clear();
            n_solids = 0;
            ramp(-9, 9, 0, -200, side, side + 200 * tanf(deg / 57.29578f)), box(-9, side - 20, 0, 9, side, 50);
            begin(style, (V3){ 0, side, 12 }), in.body_h = 1.25f, in.stick_y = 1, run_for(2.5f);
            float speed = out.speed;
            CHECK(in.pos.z < -2 && out.mode == MV_GROUND, "%s at %.0f degrees: runs up it (z %.1f, %.1f m/s)", name(style), (double)deg, (double)in.pos.z, (double)speed);
            press();
            float high = rises(1.2f, &low);
            printf(" %.2f", (double)high);
            CHECK(high > 0.8f * flat[style], "%s running up %.0f degrees at %.1f m/s: the jump is %.2f m high, %.2f on flat ground", name(style), (double)deg,
                  (double)speed, (double)high, (double)flat[style]);
            CHECK(low > -0.06f, "%s at %.0f degrees: %.2f m under the ground", name(style), (double)deg, (double)low);
        }
        printf("\n");

        clear();                                                // up and down stairs: every tap is a jump
        for (int i = 0; i < 24; i++) box(-3, 0, -4 - 0.4f * (float)(i + 1), 3, 0.17f * (float)(i + 1), -4 - 0.4f * (float)i);
        for (int down = 0; down < 2; down++) {
            begin(style, (V3){ 0, down ? ground_at((V3){ 0, 3, -13.5f }) : 0, down ? -13.5f : 0 }), in.body_h = 1.25f, in.stick_y = down ? -0.6f : 0.6f;
            in.pos.y = ground_at((V3){ 0, 5, in.pos.z });
            int taps = 0;
            for (int i = 0; i < 180 && in.pos.z > -13.6f && in.pos.z < 0.1f; i++) {
                if (i % 60 == 40) press(), taps++;
                if (i % 60 == 43) in.jump = false;
                frame(1 / 60.0f);
            }
            run_for(0.3f);
            CHECK(taps && all_jumps() + said("climbs") >= taps, "%s on stairs: %d taps, %d jumps", name(style), taps, all_jumps());
        }

        clear(), begin(style, (V3){ 0, 0, 0 }), in.stick_y = 1;  // held: he hops on
        mv_tune.auto_hop = 1, run_for(0.5f), in.jump = true, in.pressed = MV_TOUCH_JUMP, run_for(4);
        CHECK(all_jumps() >= 5, "%s, jump held for 4 s: %d jumps", name(style), all_jumps());

        clear(), begin(style, (V3){ 0, 0, 0 }), in.stick_y = 1;  // a tap a little too early is a jump at the landing
        run_for(0.5f), press(), run_for(0.05f), in.jump = false;
        while (in.pos.y > 0.62f || in.pos.y <= 0 || now < 1) frame(1 / 60.0f);
        press(), run_for(0.05f), in.jump = false, run_for(0.4f);
        CHECK(all_jumps() == 2, "%s: a tap just before the landing: %d jumps", name(style), all_jumps());
    }

    // given back, and a press right then
    for (int c = 0; c < 7; c++) {
        static const char *const WHAT[] = { "0.1 s after the action button", "with the action button still down", "tapped 0.15 s before he is free", "held since 1 s before he is free",
                                            "taken a little over the ground", "at a wall", "while he comes to a stand" };
        clear(), begin(QM_PRESET_APEX_LEGENDS, (V3){ 0, 0, 0 }), in.body_h = 1.25f, in.stick_y = 1, mv_tune.auto_hop = 1;
        if (c == 5) box(-9, 0, -4, 9, 9, -3);
        run_for(c == 5 ? 2 : 0.5f);
        CHECK(c == 5 || out.holds, "runs");
        if (c < 2) {
            in.act = true, run_for(0.1f), in.act = c == 1, run_for(0.1f);
            CHECK(!out.holds, "the action button gives him back");
        } else if (c < 4) {
            in.busy = "a test", run_for(0.3f), press(), run_for(0.05f), in.jump = c == 3, run_for(c == 3 ? 1 : 0.1f), in.busy = 0;
        } else if (c == 4) {
            in.busy = "a test", run_for(0.1f), in.busy = 0, in.pos.y = 0.28f, in.vel = (V3){ 0, -0.5f, 0 };
        } else if (c == 6) {
            in.stick_y = 0;
            while (out.holds) frame(1 / 60.0f);
        }
        if (c != 2 && c != 3) press();
        float high = rises(0.7f, 0);
        CHECK(all_jumps() && high > 0.8f, "jump %s: %d jumps, %.2f m high", WHAT[c], all_jumps(), (double)high);
        if (c == 1) {                                           // and the button still works for the next press
            in.act = false, run_for(0.6f), in.act = true, frame(1 / 60.0f);
            CHECK(!out.holds, "the action button after a jump");
        }
    }

    // Apex: a low edge is jumped, a high one climbed
    for (int c = 0; c < 2; c++) {
        clear(), begin(QM_PRESET_APEX_LEGENDS, (V3){ 0, 0, 0 }), in.body_h = 1.25f, in.stick_y = 1;
        box(-9, 0, -30, 9, c ? 1.7f : 0.5f, -4), run_for(0.05f);
        while (in.pos.z > -3.3f) frame(1 / 60.0f);
        press();
        float most = 0;
        for (int i = 0; i < 60; i++) frame(1 / 60.0f), most = fmaxf(most, in.pos.y), in.jump = i < 3;
        CHECK(c ? said("climbs") == 1 : !said("climbs") && all_jumps() == 1 && most > 1, "an edge %s: %.2f m high, %s", c ? "of 1.7 m" : "of 0.5 m", (double)most, logged);
        CHECK(in.pos.z < -4 && in.pos.y > 0.49f, "he gets up there");
    }

    // a press that comes to nothing leaves a line saying why, one for each press
    for (int c = 0; c < 4; c++) {
        static const char *const WHY[] = { "jump ignored: targeting", "jump ignored: a ladder", "jump ignored: in the air", "jump ignored: off" };
        clear(), begin(QM_PRESET_APEX_LEGENDS, (V3){ 0, c == 2 ? 40 : 0, 0 }), in.stick_y = 1, run_for(0.3f);
        in.target = !c, in.busy = c == 1 ? "a ladder" : 0, in.on = c != 3, run_for(0.1f);
        for (int i = 0; i < 2; i++) press(), run_for(0.05f), in.jump = false, run_for(0.45f);
        CHECK(said("jump ignored") == (c < 3 ? 2 : 0) && (c == 3 || said(WHY[c]) == 2), "no reason for a lost press, case %d: %s", c, logged);
    }
    clear(), begin(QM_PRESET_APEX_LEGENDS, (V3){ 0, 0, 0 }), in.stick_y = 1, run_for(0.3f), press(), rises(1.5f, 0);
    CHECK(!said("jump ignored"), "a press that worked: %s", logged);
    printf("jumps: standing, slopes, stairs, held, early, after the action button, at a wall, over low edges, and why a press came to nothing\n");
}

// the module's own maths (mods/movement-styles/math.h) against this PC's
float shim_worst(float *where);

// The same zigzag as test_movement_styles_game.py's run_speed, on the PC: the speed after each second, for the module to be compared with
static void trace(int style, int fps, float seconds) {
    clear();
    begin(style, (V3){ 0, 0, 0 });
    mv_tune.strafe_help = mv_tune.stick_taps = true, mv_tune.auto_hop = 1;     // as the settings page has it
    in.stick_y = 1;
    for (int i = 0; i < (fps / 4 > 1 ? fps / 4 : 1); i++) frame(1.0f / (float)fps);
    in.jump = true, in.pressed = MV_TOUCH_JUMP;
    for (int i = 0; i < (int)(seconds * (float)fps + 0.5f); i++) {
        float t = (float)i / (float)fps;
        bool straight = t < 1;
        in.stick_x = straight ? 0 : (int)(t / 0.5f) % 2 ? 0.8511f : -0.8511f, in.stick_y = straight ? 1 : 0.4444f;    // after the stick's dead zone
        V3 last = in.pos;
        frame(1.0f / (float)fps);
        if ((i + 1) % fps == 0) printf("%.3f ", (double)(hypotf(in.pos.x - last.x, in.pos.z - last.z) * (float)fps));
        if (loud && out.let_go) printf("let go ");
    }
    printf("\n");
}

int main(int n, char **arg) {
    if (n == 5 && !strcmp(arg[1], "trace")) { trace(atoi(arg[2]), atoi(arg[3]), (float)atof(arg[4])); return 0; }
    const char *what = n > 1 ? arg[1] : "";
    loud = n > 2;
    if (!strcmp(what, "compare")) compare();
    if (!strcmp(what, "sandbox")) sandbox();
    if (!strcmp(what, "stick")) stick();
    if (!strcmp(what, "moves")) moves();
    if (!strcmp(what, "places")) places();
    if (!strcmp(what, "manners")) manners();
    if (!strcmp(what, "jumps")) jumps();
    if (!strcmp(what, "maths")) {
        float at, w = shim_worst(&at);
        printf("maths: the module's own is within %.1e of the PC's\n", (double)w);
        CHECK(w < 2e-6f, "off by %g at %g", (double)w, (double)at);
    }
    return bad ? 1 : 0;
}
