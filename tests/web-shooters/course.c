// SPDX-License-Identifier: GPL-3.0-only
// Flies a map's course with the Web Shooters' own swing core: the map's collision triangles, a Link who stands on a platform, and a pilot who
// tries every moment to let go. For tests/test_course.py, which says what the numbers mean.
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "../../mods/web-shooters/src/swing.c"

// ---- the map: triangles in a tree of boxes ----
typedef struct { V3 a, u, v, n; } Tri;
typedef struct { float lo[3], hi[3]; int left, first, count; } Node;
static Tri *tris; static int *order, n_tris, n_nodes; static Node *nodes;
static bool host_rule; // every hit is a movable actor, as the hosts of tools/kaemap.py were to the mod up to 0.1.1
static float at3(V3 v, int k) { return k == 0 ? v.x : k == 1 ? v.y : v.z; }
static int axis_; static float mid3(int t) { return 3 * at3(tris[t].a, axis_) + at3(tris[t].u, axis_) + at3(tris[t].v, axis_); }
static int by_mid(const void *a, const void *b) { float d = mid3(*(const int *)a) - mid3(*(const int *)b); return d < 0 ? -1 : d > 0; }
static int grow(int first, int count) {
    int me = n_nodes++; Node n = { { 1e9f, 1e9f, 1e9f }, { -1e9f, -1e9f, -1e9f }, 0, first, count };
    for (int i = first; i < first + count; i++) for (int c = 0; c < 3; c++) {
        const Tri *t = &tris[order[i]]; V3 p = c == 0 ? t->a : v_add(t->a, c == 1 ? t->u : t->v);
        for (int k = 0; k < 3; k++) { n.lo[k] = wm_min(n.lo[k], at3(p, k) - 1e-3f); n.hi[k] = wm_max(n.hi[k], at3(p, k) + 1e-3f); }
    }
    if (count > 4) {
        axis_ = 0; for (int k = 1; k < 3; k++) if (n.hi[k] - n.lo[k] > n.hi[axis_] - n.lo[axis_]) axis_ = k;
        qsort(order + first, (size_t)count, sizeof *order, by_mid);
        n.count = 0; int half = count / 2; grow(first, half); n.left = grow(first + half, count - half); // the first child is the next node
    }
    nodes[me] = n; return me;
}
static bool behind; // also hit triangles from behind: to ask whether a point is inside something
static bool trace(V3 a, V3 b, WebHit *hit) {
    V3 way = v_sub(b, a); float o[3] = { a.x, a.y, a.z }, inv[3], best = 1; const Tri *who = 0;
    for (int k = 0; k < 3; k++) { float d = at3(way, k); inv[k] = 1 / (wm_abs(d) < 1e-9f ? 1e-9f : d); }
    int stack[64], n = 0; stack[n++] = 0;
    while (n) {
        int at = stack[--n]; const Node *q = &nodes[at]; float t0 = 0, t1 = best;
        for (int k = 0; k < 3; k++) { float x = (q->lo[k] - o[k]) * inv[k], y = (q->hi[k] - o[k]) * inv[k]; t0 = wm_max(t0, wm_min(x, y)); t1 = wm_min(t1, wm_max(x, y)); }
        if (t0 > t1) continue;
        if (!q->count) { stack[n++] = q->left; stack[n++] = at + 1; continue; }
        for (int i = q->first; i < q->first + q->count; i++) {
            const Tri *t = &tris[order[i]]; float det = -v_dot(way, t->n); if (behind ? wm_abs(det) <= 1e-12f : det <= 1e-12f) continue; // from the front only
            V3 s = v_sub(a, t->a), e = v_cross(s, way); float d = v_dot(s, t->n) / det, u = v_dot(t->v, e) / det, v = -v_dot(t->u, e) / det;
            if (d >= 0 && d < best && u >= -1e-5f && v >= -1e-5f && u + v <= 1 + 1e-5f) { best = d; who = t; }
        }
    }
    if (!who) return false;
    if (hit) *hit = (WebHit){ v_mad(a, way, best), v_unit(who->n, UP), best * v_len(way), host_rule ? 1 : 0 };
    return true;
}
bool web_ray(V3 a, V3 b, int kind, WebHit *hit) { (void)kind; return trace(a, b, hit); }
bool web_actor_to_world(uint64_t id, V3 l, V3 *w) { *w = l; return id == 1; }
bool web_actor_to_local(uint64_t id, V3 w, V3 *l) { *l = w; return id == 1; }
static bool loud; static float bump; // the hardest knock
#include <stdarg.h>
void web_log(const char *f, ...) {
    char s[256]; va_list v; va_start(v, f); vsnprintf(s, sizeof s, f, v); va_end(v); float x;
    if (sscanf(s, "wall hit at %f", &x) == 1 && x > bump) bump = x;
    if (loud) printf("      %5.2f s  %s\n", W.now, s);
}

// ---- Link, his camera and the game's own fall (as in world.h) ----
static struct { WebIn in; WebOut out; float yaw, pitch; bool was_held; } L;
#define DT (1 / 60.f)
static void camera_behind(void) {
    float sy, cy, sp, cp; wm_sincos(L.yaw, &sy, &cy); wm_sincos(L.pitch, &sp, &cp); WebIn *i = &L.in;
    i->cam_f = v3(-sy * cp, sp, -cy * cp); i->cam_r = v3(cy, 0, -sy); i->cam_u = v_cross(i->cam_r, i->cam_f);
    V3 eye = v3(i->pos.x, i->pos.y + i->body_h * 0.9f, i->pos.z), way = v3(sy * 4, 1 - sp * 3, cy * 4); WebHit h;
    i->cam_pos = trace(eye, v_add(eye, way), &h) ? v_mad(eye, v_unit(way, eye), wm_max(0.1f, h.dist - 0.2f)) : v_add(eye, way);
}
static void look(V3 at) { // the middle of the picture on this point; the swing camera's own offset counts too
    for (int k = 0; k < 4; k++) {
        camera_behind(); V3 from = W.cam_on ? v_add(v_add(L.in.pos, v3(0, W.mid, 0)), W.cam_him) : L.in.cam_pos, d = v_sub(at, from);
        L.yaw = wm_atan2(-d.x, -d.z); L.pitch = wm_clamp(wm_atan2(d.y, v_len(v_flat(d))), -1.2f, 1.2f);
    }
}
static void game_step(void) {
    camera_behind(); L.in.dt = DT; web_core_step(&L.in, &L.out);
    L.in.jump_pressed = L.in.toggle_pressed = L.in.camera_toggle_pressed = false;
    if (L.out.holds_link) { L.in.pos = L.out.pos; L.in.vel = L.out.vel; L.in.fwd = L.out.fwd; }
    else {
        if (L.was_held) L.in.vel = L.out.vel;
        L.in.vel.y -= 18 * DT; V3 to = v_mad(L.in.pos, L.in.vel, DT), up = v3(0, 0.6f, 0); WebHit h;
        if (trace(v_add(L.in.pos, up), v_add(to, up), &h)) { to = L.in.pos; L.in.vel.x = L.in.vel.z = 0; }
        if (trace(v_add(to, up), v3(to.x, to.y - 0.02f, to.z), &h)) { to.y = h.pos.y; L.in.vel = v3(L.in.vel.x * 0.8f, 0, L.in.vel.z * 0.8f); }
        L.in.pos = to;
    }
    L.was_held = L.out.holds_link;
}

// ---- a leg of the course: stand, one or more webs, land ----
enum { MAX_KNOTS = 8, TIMES = 56 };
#define TICK 3 /* frames between two moments to let go that are tried: 0.05 s */
static struct { char name[64]; V3 from, to; float r; int knots; V3 knot[MAX_KNOTS]; float kr; bool simple; } leg;
typedef struct { __typeof__(W) w; __typeof__(L) l; float bump; } State;
static State now(void) { State s; s.w = W; s.l = L; s.bump = bump; return s; }
static void back_to(const State *s) { W = s->w; L = s->l; bump = s->bump; }
static float level(V3 a, V3 b) { return v_len(v_flat(v_sub(a, b))); }
static void steer(V3 to, bool land) { // the camera looks where he wants to go
    V3 d = v_flat(v_sub(to, L.in.pos)); if (v_len(d) > 1) { L.yaw = wm_atan2(-d.x, -d.z); }
    L.pitch = -0.1f; L.in.stick_x = 0; L.in.stick_y = 1;
    if (!land || leg.simple) return;
    float h = L.in.pos.y - to.y, vy = L.in.vel.y, q = vy * vy + 36 * h, t = q > 0 ? (vy + wm_sqrt(q)) / 18 : 0; // where he comes down, if nothing is done
    V3 v = v_flat(L.in.vel); float s = v_len(v), slide = wm_max(0, (s - 6.4f) / 2);
    V3 miss = v_sub(v_flat(v_sub(to, L.in.pos)), v_mad(v_mul(v, t), v_unit(v, UP), s > 0.1f ? slide : 0)); float m = v_len(miss);
    float sy, cy; wm_sincos(L.yaw, &sy, &cy); V3 f = v3(-sy, 0, -cy), r = v3(cy, 0, -sy); float k = wm_min(1, m / 1.5f) / wm_max(m, 0.01f);
    L.in.stick_y = v_dot(miss, f) * k; L.in.stick_x = v_dot(miss, r) * k;
}
static bool shoot(int k) { // from standing or from the air: aim at the knot, keep the button down until the web is there
    if (!L.out.holds_link) { L.in.stick_x = L.in.stick_y = 0; }
    for (int f = 0; f < 150; f++) {
        look(leg.knot[k]); L.in.fire_held = false;
        bool ready = L.out.aim_ok && v_len(v_sub(L.out.aim, leg.knot[k])) < leg.kr + 1.5f; // the marker is on it
        if (ready) L.in.fire_held = true;
        if (L.was_held) { float y = L.yaw, p = L.pitch; steer(leg.knot[k], false); L.yaw = y; L.pitch = p; }
        game_step();
        if (L.out.mode == WEB_SWING) return !W.web.tow && v_len(v_sub(W.web.p, leg.knot[k])) < leg.kr + 2.5f;
        if (L.was_held && f > 2 && !L.out.holds_link) return false;
        if (L.out.mode == WEB_SKID) return false;
    }
    return false;
}
static bool landed(void) { // on foot: does he come to rest on the platform?
    L.in.stick_x = L.in.stick_y = 0; for (int f = 0; f < 40; f++) game_step();
    return level(L.in.pos, leg.to) < leg.r - 0.15f && wm_abs(L.in.pos.y - leg.to.y) < 0.6f;
}
static bool finish(void) {
    for (int f = 0; f < 480; f++) {
        steer(leg.to, true); if (L.out.mode == WEB_SKID) L.in.stick_x = L.in.stick_y = 0;
        L.in.fire_held = false; game_step();
        if (!L.out.holds_link) return landed();
        if (L.in.pos.y < leg.to.y - 25) return false;
    }
    return false;
}
// hold on to knot k; at each moment that is tried, let go and see what comes of it. next = the state with the following web on, or landed
static int swing(int k, bool ok[TIMES], State next[TIMES]) {
    int good = 0;
    for (int i = 0; i < TIMES; i++) ok[i] = false;
    for (int i = 0; i < TIMES; i++) {
        for (int f = 0; f < (i ? TICK : 12); f++) { // the first is 0.2 s after the shot
            steer(k + 1 < leg.knots ? leg.knot[k + 1] : leg.to, false); L.in.fire_held = true; game_step();
            if (L.out.mode != WEB_SWING) return good;
        }
        State s = now(); L.in.fire_held = false; game_step();
        ok[i] = k + 1 < leg.knots ? shoot(k + 1) : finish();
        if (getenv("COURSE_DEBUG")) fprintf(stderr, "  web %d let go at %.2f s: %s, ends at %.1f %.1f %.1f, knock %.1f\n", k + 1, 0.2 + 0.05 * i, ok[i] ? "ok" : "no", L.in.pos.x, L.in.pos.y, L.in.pos.z, bump);
        if (ok[i]) { if (next) next[i] = now(); good++; }
        back_to(&s);
    }
    return good;
}
static float best_run(const bool ok[TIMES], int *from) { // the longest unbroken run of moments, in seconds
    int best = 0, at = 0; for (int i = 0, n = 0; i < TIMES; i++) { n = ok[i] ? n + 1 : 0; if (n > best) { best = n; at = i - n + 1; } }
    if (from) *from = at;
    return (float)(best * TICK) * DT;
}
enum { TRY = 5 };
static float solve(int k, int *when) { // from "web k is on": the widest window of the last swing that can be reached; when[] = the moments to get there
    bool ok[TIMES]; State *next = k + 1 < leg.knots ? malloc(sizeof(State) * TIMES) : 0; float best = 0;
    int good = swing(k, ok, next), at;
    if (!next) { best = best_run(ok, &at); when[k] = at + (int)(best / DT / TICK / 2 + 0.01f); return best; }
    int step = good > TRY ? good / TRY : 1, n = 0;
    for (int i = 0; i < TIMES; i++) if (ok[i] && n++ % step == step / 2) {
        int w[MAX_KNOTS]; back_to(&next[i]); float r = solve(k + 1, w);
        if (r > best) { best = r; memcpy(when, w, sizeof w); when[k] = i; }
    }
    free(next); return best;
}
static bool start_leg(float body_h) {
    web_tune = (WebTune){ 1, 1, 1, 1, 1, 1 }; bump = 0; memset(&L, 0, sizeof L);
    L.in = (WebIn){ .body_h = body_h, .pos = leg.from, .fwd = { 0, 0, -1 }, .cam_fov = 0.87f, .allowed = true };
    web_core_reset(); look(leg.knot[0]); L.in.toggle_pressed = true;
    for (int f = 0; f < 96; f++) { look(leg.knot[0]); game_step(); }
    if (v_len(v_sub(L.in.pos, leg.from)) > 0.7f) { printf("  %s: he doesn't stand at the start: %.2f %.2f %.2f\n", leg.name, L.in.pos.x, L.in.pos.y, L.in.pos.z); return false; }
    return shoot(0);
}
static void fly_leg(float body_h, bool show) {
    int when[MAX_KNOTS] = { 0 };
    if (!start_leg(body_h)) { printf("RESULT|%s|%d|%d|%.2f|0|no web\n", leg.name, host_rule, leg.simple, body_h); return; }
    State s0 = now(); float last = solve(0, when);
    printf("RESULT|%s|%d|%d|%.2f|%d|", leg.name, host_rule, leg.simple, body_h, last > 0);
    // along that way: how long is the time to let go, web by web? For an earlier web a moment counts when the rest can still be done
    back_to(&s0); float knock = 0;
    for (int k = 0; k < leg.knots && last > 0; k++) {
        bool ok[TIMES]; State *next = malloc(sizeof(State) * TIMES), here = now(); swing(k, ok, next);
        if (k + 1 < leg.knots) for (int i = 0; i < TIMES; i++) if (ok[i] && abs(i - when[k]) < 14) { int w[MAX_KNOTS]; back_to(&next[i]); ok[i] = solve(k + 1, w) > 0; }
        int a = when[k], b = when[k]; while (a > 0 && ok[a - 1]) a--; while (b + 1 < TIMES && ok[b + 1]) b++;
        printf("%s%.2f", k ? "," : "", ok[when[k]] ? (float)((b - a + 1) * TICK) * DT : 0.f);
        back_to(&here); if (ok[when[k]]) { back_to(&next[when[k]]); knock = wm_max(knock, bump); } else break;
        free(next);
    }
    printf("|%.1f\n", knock);
    if (show && last > 0) { // once more, written down
        back_to(&s0); loud = true; printf("PATH|%s", leg.name);
        loud = false;
        for (int k = 0; k < leg.knots; k++) {
            for (int f = 0; f < 12 + when[k] * TICK; f++) { steer(k + 1 < leg.knots ? leg.knot[k + 1] : leg.to, false); L.in.fire_held = true; game_step(); if (f % 6 == 0) printf("|%.2f %.2f %.2f", L.in.pos.x, L.in.pos.y, L.in.pos.z); }
            L.in.fire_held = false; game_step();
            if (k + 1 < leg.knots) shoot(k + 1);
        }
        for (int f = 0; f < 480 && L.out.holds_link; f++) { steer(leg.to, true); L.in.fire_held = false; game_step(); if (f % 6 == 0) printf("|%.2f %.2f %.2f", L.in.pos.x, L.in.pos.y, L.in.pos.z); }
        printf("\n");
    }
}

// ---- on foot: where he can walk (slopes to 45 degrees), climb (steps to 1 m, as seen in the game) or drop to, and from where he can't come back ----
#define CELL 0.4f
enum { SPOTS = 1 << 21, SIDE = 1024 };
typedef struct { short x, z; float y; int next; } Spot; // next: another height in the same column
static Spot *spots; static int n_spots, *column, holes;
static int spot(int x, int z, float y, bool make) {
    if (x < 0 || z < 0 || x >= SIDE || z >= SIDE) return -1;
    int *c = &column[z * SIDE + x]; for (int i = *c; i >= 0; i = spots[i].next) if (wm_abs(spots[i].y - y) < 0.12f) return i;
    if (!make || n_spots >= SPOTS) return -1;
    spots[n_spots] = (Spot){ (short)x, (short)z, y, *c }; return *c = n_spots++;
}
static V3 place(const Spot *s) { return v3(((float)s->x + 0.5f) * CELL - 60, s->y, ((float)s->z + 0.5f) * CELL - 300); }
static int stand(V3 p) { // the ground under p
    WebHit h; int x = (int)((p.x + 60) / CELL), z = (int)((p.z + 300) / CELL); Spot s = { (short)x, (short)z, p.y, 0 }; V3 c = place(&s);
    return trace(v3(c.x, p.y + 0.9f, c.z), v3(c.x, p.y - 90, c.z), &h) && h.normal.y > 0.7f ? spot(x, z, h.pos.y, true) : -1;
}
static int go(int i, int dx, int dz) { // one cell on, or -1
    Spot s = spots[i], t = s; t.x = (short)(t.x + dx); t.z = (short)(t.z + dz); V3 a = place(&s), b = place(&t), way = v_sub(b, a); WebHit h; float up = CELL + 0.02f;
    for (int k = 0; k < 3; k++) { // something steep in the way: at his chest it stops him, below 1 m he climbs it
        float y = 1.2f - 0.4f * (float)k; if (!trace(v3(a.x, a.y + y, a.z), v3(b.x + way.x * 0.6f, b.y + y, b.z + way.z * 0.6f), &h) || h.normal.y >= 0.7f) continue;
        if (!k) return -1;
        up = 1; break;
    }
    float from = a.y + 1.2f;
    for (int k = 0;; k++) { // over an edge onto steep rock: he slides on, outwards
        if (k == 40) return -1;
        if (!trace(v3(b.x, from, b.z), v3(b.x, a.y - 90, b.z), &h)) { // nothing stops him and nothing is below: he falls out of the map
            if (holes++ < 12) printf("HOLE|%.1f %.1f %.1f\n", b.x, a.y, b.z);
            return -1;
        }
        if (h.pos.y > a.y + up || (k && h.pos.y > from - 1.7f)) return -1;
        if (h.normal.y >= 0.7f) break;
        if (h.pos.y > a.y - 0.5f) return -1;
        from = h.pos.y + 2; t.x = (short)(t.x + dx); t.z = (short)(t.z + dz); b = place(&t);
    }
    float y = h.pos.y; if (trace(v3(b.x, y + 0.1f, b.z), v3(b.x, y + 1.5f, b.z), &h)) return -1;
    for (int k = 0; k < 8; k++) { // and room for his body, 0.3 m to every side
        float sn, cs; wm_sincos((float)k * WM_PI / 4, &sn, &cs); V3 o = v3(b.x, y + 1, b.z);
        if (trace(o, v3(o.x + sn * 0.3f, o.y, o.z + cs * 0.3f), &h) && h.normal.y < 0.7f) return -1;
    }
    int inside = 0; behind = true; // not inside a trunk: more ways out above him than in. Asked beside the middle, off the seams, by three rays
    for (int k = 0; k < 3; k++) {
        float x = b.x + 0.037f - 0.029f * (float)k, z = b.z - 0.023f + 0.031f * (float)k, at = y + 0.7f; int out = 0;
        for (int n = 0; n < 30 && trace(v3(x, at, z), v3(x, y + 200, z), &h); n++) { out += h.normal.y > 0 ? 1 : -1; at = h.pos.y + 0.002f; }
        inside += out > 0;
    }
    behind = false; return inside >= 2 ? -1 : spot(t.x, t.z, y, true);
}
static int walk(const char *path) { // lines: name x y z; the first is the start
    static struct { char name[32]; V3 p; int at; } from[64]; int n = 0; FILE *f = fopen(path, "r"); if (!f) return 2;
    while (n < 64 && fscanf(f, "%31s %f %f %f", from[n].name, &from[n].p.x, &from[n].p.y, &from[n].p.z) == 4) n++;
    fclose(f); spots = malloc(sizeof *spots * SPOTS); column = malloc(sizeof *column * SIDE * SIDE); memset(column, -1, sizeof *column * SIDE * SIDE);
    int (*to)[4] = malloc(sizeof *to * SPOTS); char *seen = calloc(SPOTS, 1), *home = calloc(SPOTS, 1);
    for (int k = 0, done = 0; k < n; k++) {
        from[k].at = stand(from[k].p); if (from[k].at < 0) { printf("WALK|%s|no ground there\n", from[k].name); continue; }
        for (; done < n_spots; done++) { to[done][0] = go(done, 1, 0); to[done][1] = go(done, -1, 0); to[done][2] = go(done, 0, 1); to[done][3] = go(done, 0, -1); }
        if (k == 0) for (int i = 0; i < n_spots; i++) seen[i] = 1; // all that is known by now was reached from the start
    }
    int s = from[0].at; if (s < 0) return 1;
    int *first = malloc(sizeof(int) * SPOTS), *link = malloc(sizeof(int) * SPOTS * 4), *todo = malloc(sizeof(int) * SPOTS), m = 0; memset(first, -1, sizeof(int) * SPOTS);
    for (int i = 0; i < n_spots; i++) for (int d = 0; d < 4; d++) if (to[i][d] >= 0) { link[i * 4 + d] = first[to[i][d]]; first[to[i][d]] = i * 4 + d; }
    home[s] = 1; todo[m++] = s; while (m) { int i = todo[--m]; for (int e = first[i]; e >= 0; e = link[e]) if (!home[e / 4]) { home[e / 4] = 1; todo[m++] = e / 4; } }
    for (int k = 1; k < n; k++) if (from[k].at >= 0) printf("WALK|%s|%d|%d\n", from[k].name, seen[from[k].at], home[from[k].at]);
    int k0 = -1, k1 = -1; for (int k = 0; k < n; k++) { if (!strcmp(from[k].name, "K")) k0 = from[k].at; if (!strcmp(from[k].name, "FINISH")) k1 = from[k].at; }
    if (k0 >= 0 && k1 >= 0) { // and from the last ledge up to the finish: nothing else leads there
        char *up = calloc(SPOTS, 1); m = 0; up[k0] = 1; todo[m++] = k0;
        while (m) { int i = todo[--m]; for (int d = 0; d < 4; d++) if (to[i][d] >= 0 && !up[to[i][d]]) { up[to[i][d]] = 1; todo[m++] = to[i][d]; } }
        printf("LAST|%d\n", up[k1]);
    }
    int stuck = 0; for (int i = 0; i < n_spots; i++) if (!home[i] && stuck++ < 12) { V3 p = place(&spots[i]); printf("STUCK|%.1f %.1f %.1f\n", p.x, p.y, p.z); }
    printf("SPOTS|%d|%d|%d\n", n_spots, stuck, holes); return 0;
}

int main(int argc, char **argv) { // course <triangles.f32> <legs.txt> [leg number ...]  or  course <triangles.f32> walk <places.txt>
    if (argc < 3) return 2;
    FILE *f = fopen(argv[1], "rb"); if (!f) return 2;
    fseek(f, 0, SEEK_END); n_tris = (int)(ftell(f) / 36); rewind(f);
    float *raw = malloc((size_t)n_tris * 36); if (fread(raw, 36, (size_t)n_tris, f) != (size_t)n_tris) return 2;
    fclose(f); tris = malloc(sizeof *tris * (size_t)n_tris); order = malloc(sizeof *order * (size_t)n_tris); nodes = malloc(sizeof *nodes * (size_t)n_tris * 2);
    for (int i = 0; i < n_tris; i++) {
        float *r = raw + 9 * i; V3 a = v3(r[0], r[1], r[2]), u = v_sub(v3(r[3], r[4], r[5]), a), v = v_sub(v3(r[6], r[7], r[8]), a);
        tris[i] = (Tri){ a, u, v, v_cross(u, v) }; order[i] = i;
    }
    grow(0, n_tris);
    if (!strcmp(argv[2], "walk")) return argc > 3 ? walk(argv[3]) : 2;
    f = fopen(argv[2], "r"); if (!f) return 2;
    int rule, simple, show; float h; char line[1024];
    for (int n = 0; fgets(line, sizeof line, f); n++) {
        int used = 0, wanted = argc == 3; for (int i = 3; i < argc; i++) wanted |= atoi(argv[i]) == n;
        if (!wanted) continue;
        memset(&leg, 0, sizeof leg); char *p = line;
        if (sscanf(p, "%63s %d %d %d %f %f %f %f %f %f %f %f %f %d%n", leg.name, &rule, &simple, &show, &h, &leg.from.x, &leg.from.y, &leg.from.z, &leg.to.x, &leg.to.y, &leg.to.z,
                   &leg.r, &leg.kr, &leg.knots, &used) != 14 || leg.knots < 1 || leg.knots > MAX_KNOTS) return 3;
        p += used; for (int k = 0; k < leg.knots; k++) { if (sscanf(p, "%f %f %f%n", &leg.knot[k].x, &leg.knot[k].y, &leg.knot[k].z, &used) != 3) return 3; p += used; }
        host_rule = rule; leg.simple = simple; fly_leg(h, show); fflush(stdout);
    }
    return 0;
}
