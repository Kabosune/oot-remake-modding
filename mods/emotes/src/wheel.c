// SPDX-License-Identifier: GPL-3.0-only
// Emotes: the wheel on the screen, and short messages. Core draws filled rectangles and text; the ring is made of small squares, worked
// out once per picture size and put together to rows. Its middle stays open, so Link can be seen, and the words are above.
#include "emotes.h"

enum { MOST_RUNS = 2000, TEXT_HIGH = 16 };
enum { DARK = 0x131C18, EMPTY = 0x1B2622, READY = 0x2C4238, BROKEN = 0x3A2826, PICKED = 0xE8B83C, INK = 0xF2F2E8, FAINT = 0x9AA8A0, ON_PICKED = 0x1A1408 };
static const float WAY[SLOTS][2] = { { 0, -1 }, { .70711f, -.70711f }, { 1, 0 }, { .70711f, .70711f }, { 0, 1 }, { -.70711f, .70711f }, { -1, 0 }, { -.70711f, -.70711f } };

static int is_open, page, slot = -1;        // slot: clockwise from the top
static struct { int16_t x, y, w; int8_t sector; } run[MOST_RUNS];
static int runs, made_for, cell;

static char message[160];
static uint64_t message_from;

// ---- choosing (the game's thread) ----
static int pages(void) { return pack_count ? (pack_count + SLOTS - 1) / SLOTS : 1; }
static int shown_page(void) { return GET(page) % pages(); }      // the list may have become shorter
void wheel_open(void) {
    pack_list();                            // files may have been added since; it takes a moment and the wheel says so
    SET(slot, -1);
    SET(is_open, 1);
}
void wheel_close(void) { SET(is_open, 0); }
bool wheel_is_open(void) { return GET(is_open); }
void wheel_page(void) {
    if (pack_ready())
        SET(page, (shown_page() + 1) % pages());
    SET(slot, -1);
}
void wheel_point(int32_t x, int32_t y) {    // the stick: up is positive
    float fx = (float)x, fy = (float)-y, best = 0;
    int to = -1;
    if (fx * fx + fy * fy < 14000.0f * 14000.0f)
        return;                             // let go: the choice stays
    for (int i = 0; i < SLOTS; i++) {
        float d = fx * WAY[i][0] + fy * WAY[i][1];
        if (d > best)
            best = d, to = i;
    }
    SET(slot, to);
}
int wheel_picked(void) {
    int i = shown_page() * SLOTS + GET(slot);
    return GET(slot) >= 0 && pack_ready() && i < pack_count ? i : -1;
}

void toast(const char *a, const char *b, const char *c) {
    const char *part[3] = { a, b, c };
    size_t n = 0;
    SET(message_from, 0);
    for (int i = 0; i < 3; i++)
        for (const char *p = part[i]; p && *p && n < sizeof message - 1;)
            message[n++] = *p++;
    message[n] = 0;
    KAE_LOG("emotes: on the screen: %s", message);
    SET(message_from, os_tick());
}

// ---- drawing (the game's drawing thread) ----
static void make(int height) {
    float outer = 0.36f * (float)height, inner = 0.17f * (float)height;
    cell = height / 160 < 4 ? 4 : height / 160;
    runs = 0;
    int n = (int)outer / cell + 1;
    for (int j = -n; j < n; j++) {
        int was = -1;
        for (int i = -n; i < n; i++) {
            float x = ((float)i + .5f) * (float)cell, y = ((float)j + .5f) * (float)cell, r = x * x + y * y, best = 0, next = 0;
            int in = -1;
            for (int k = 0; k < SLOTS; k++) {
                float d = x * WAY[k][0] + y * WAY[k][1];
                if (d > best) next = best, best = d, in = k;
                else if (d > next) next = d;
            }
            if (r > outer * outer || r < inner * inner || best - next < 0.6f * (float)cell)
                in = -1;                    // outside, or the gap between two
            if (in >= 0 && in == was)
                run[runs - 1].w = (int16_t)(run[runs - 1].w + cell);
            else if (in >= 0 && runs < MOST_RUNS)
                run[runs].x = (int16_t)(i * cell), run[runs].y = (int16_t)(j * cell), run[runs].w = (int16_t)cell, run[runs++].sector = (int8_t)in;
            was = in;
        }
    }
    made_for = height;
}

static void centred(int x, int y, int scale, uint32_t rgb, const char *text) { kae_draw_text(x - kae_text_width(scale, text) / 2, y, scale, rgb, text); }

static void name(int x, int y, int most, int scale, uint32_t rgb, const char *text) {      // over as many lines as it needs, around y
    char lines[4][52];
    int count = 0, n = 0;
    lines[0][0] = 0;
    for (const char *p = text; *p && count < 4;) {
        const char *end = p;
        while (*end && *end != ' ') end++;
        int before = n;
        if (n && n < 51) lines[count][n++] = ' ';
        for (const char *q = p; q < end && n < 51; q++) lines[count][n++] = *q;
        lines[count][n] = 0;
        if (before && kae_text_width(scale, lines[count]) > most) {
            lines[count][before] = 0, n = 0;
            if (++count < 4) lines[count][0] = 0;
            continue;                       // this word again, on the next line
        }
        p = *end ? end + 1 : end;
    }
    count = count < 4 ? count + 1 : 4;
    for (int i = 0; i < count; i++)
        centred(x, y - count * TEXT_HIGH * scale / 2 + i * TEXT_HIGH * scale, scale, rgb, lines[i]);
}

static void box(int x, int y, int scale, uint32_t rgb, const char *text) {
    int w = kae_text_width(scale, text), pad = 6 * scale;
    kae_draw_rect(x - w / 2 - pad, y - pad / 2, w + 2 * pad, TEXT_HIGH * scale + pad, DARK);
    centred(x, y, scale, rgb, text);
}

static void draw(const KaeFrame *frame, void *user) {
    (void)user;
    int h = frame->height, x = frame->width / 2, small = (h + 180) / 540 < 1 ? 1 : (h + 180) / 540, big = small + 1, line = TEXT_HIGH * big + 10 * small;
    uint64_t said = GET(message_from);
    bool words = said && (float)(os_tick() - said) * tick_seconds < 3.5f;
    if (!GET(is_open)) {
        if (words)
            box(x, h * 84 / 100, big, INK, message);
        return;
    }
    if (made_for != h)
        make(h);
    int y = h * 61 / 100, picked = GET(slot), first = shown_page() * SLOTS;
    bool ready = pack_ready();
    int count = ready ? pack_count : 0;
    for (int i = 0; i < runs; i++) {
        int k = run[i].sector, e = first + k;
        kae_draw_rect(x + run[i].x, y + run[i].y, run[i].w, cell,
                      e >= count ? EMPTY : k == picked ? PICKED : pack_emote[e].problem ? BROKEN : READY);
    }
    int middle = h * 265 / 1000, wide = h * 19 / 100;
    for (int k = 0; k < SLOTS && first + k < count; k++) {
        const Emote *e = &pack_emote[first + k];
        name(x + (int)(WAY[k][0] * (float)middle), y + (int)(WAY[k][1] * (float)middle), wide, small, k == picked ? ON_PICKED : e->problem ? FAINT : INK, e->name);
    }
    if (ready && pages() > 1) {
        char number[] = "R: page 0 of 0";
        number[8] = (char)('1' + first / SLOTS), number[13] = (char)('0' + pages());
        box(x, h * 20 / 100, small, FAINT, number);
    }
    const Emote *e = ready && picked >= 0 && first + picked < count ? &pack_emote[first + picked] : 0;
    const char *say = !ready ? "Reading the SD card..." : pack_problem ? pack_problem : !e ? "Pick a dance with a stick" : e->problem ? e->problem : e->name;
    int at = h * 9 / 100;
    box(x, at, big, e && !e->problem ? PICKED : INK, say);
    box(x, at + line, small, FAINT, e && !e->problem ? "Let go to dance      B: cancel" : pack_bad_lines && ready ? "Some lines of list.txt were not understood (see the log)" : "Let go to close");
}

bool wheel_start(void) { return kae_on_draw(draw, 0, 0) == KAE_OK; }
