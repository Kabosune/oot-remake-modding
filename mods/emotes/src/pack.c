// SPDX-License-Identifier: GPL-3.0-only
// Emotes: what is in kaegae/emotes/ on the SD card. One thread of our own reads it all: the list, a dance, and its song bit by bit
// into the ring. The game's thread only asks (pack_list, pack_fetch) and looks whether it is done. Files are only ever opened to read.
#include "emotes.h"

typedef struct { void *handle; } File;
uint32_t fs_mount(const char *name) __asm__("_ZN2nn2fs19MountSdCardForDebugEPKc");
uint32_t fs_open(File *out, const char *path, int mode) __asm__("_ZN2nn2fs8OpenFileEPNS0_10FileHandleEPKci");
uint32_t fs_size(int64_t *out, File f) __asm__("_ZN2nn2fs11GetFileSizeEPlNS0_10FileHandleE");
uint32_t fs_read(size_t *got, File f, int64_t at, void *to, size_t size) __asm__("_ZN2nn2fs8ReadFileEPmNS0_10FileHandleElPvm");
void fs_close(File f) __asm__("_ZN2nn2fs9CloseFileENS0_10FileHandleE");
// The system stops the game over a file that can't be opened. nn::fs::ScopedAutoAbortDisabler switches that off for the thread it is made on
// (read in the sdk of 1.0.0 and 1.1.1: a value per thread, looked at before the switch for everybody that Core uses). `before` is what its
// destructor would put back; our thread never wants that.
void fs_never_abort_here(uint64_t *before) __asm__("_ZN2nn2fs23ScopedAutoAbortDisablerC1Ev");

#define FOLDER "kaeemote:/kaegae/emotes/"
enum { LIST_BYTES = 16384, SONG_MOST = 600 * RATE, SONG_LEAST = RATE / 10, CHUNK = 16384, READY = RATE / 2 };

Emote pack_emote[MOST_EMOTES];
int pack_count, pack_bad_lines;
const char *pack_problem, *pack_failed, *pack_no_song;
Ring ring;

static struct { uint32_t asked, done; int which; bool list, song; } job;    // the game's thread fills it in and counts `asked` up last
static _Alignas(16) uint8_t file[CLIP_MOST];                // the dance `clip` points into
static struct { bool open; File f; int64_t data; uint32_t frames, at; int unused; } song;
static bool mounted;

// ---- files ----
static uint32_t open_file(File *f, int64_t *size, const char *id, const char *ending) {
    char path[128] = FOLDER;
    size_t n = sizeof FOLDER - 1;
    while (*id && n < sizeof path - 1) path[n++] = *id++;
    while (*ending && n < sizeof path - 1) path[n++] = *ending++;
    path[n] = 0;
    uint32_t r = mounted ? 0 : fs_mount("kaeemote");
    mounted = !r;
    if (!r && !(r = fs_open(f, path, 1)) && (r = fs_size(size, *f)))
        fs_close(*f);
    return r;
}
static size_t read_file(File f, int64_t at, void *to, size_t size) {
    size_t got = 0;
    return fs_read(&got, f, at, to, size) ? 0 : got;
}

// ---- the list ----
static bool good_id(const char *s, int n) {
    for (int i = 0; i < n; i++)
        if (!((s[i] >= 'a' && s[i] <= 'z') || (s[i] >= '0' && s[i] <= '9') || s[i] == '-' || s[i] == '_'))
            return false;
    return n > 0 && n <= 24;
}
static bool good_file(const char *s, int n) {
    for (int i = 0; i < n; i++)
        if (!((s[i] >= 'a' && s[i] <= 'z') || (s[i] >= 'A' && s[i] <= 'Z') || (s[i] >= '0' && s[i] <= '9') || s[i] == '-' || s[i] == '_' || (s[i] == '.' && i)))
            return false;
    return n > 0 && n <= 60;
}
static bool begins(const char **s, const char *end, const char *with) {
    const char *p = *s;
    for (; *with; with++, p++)
        if (p == end || *p != *with)
            return false;
    *s = p;
    return true;
}
static bool number(const char **s, const char *end, double *out) {      // digits, and up to 9 more behind a dot
    const char *p = *s;
    double v = 0, part = 1;
    int digits = 0;
    for (; p < end && *p >= '0' && *p <= '9' && digits < 9; p++, digits++)
        v = v * 10 + (*p - '0');
    if (!digits)
        return false;
    if (p < end && *p == '.')
        for (p++; p < end && *p >= '0' && *p <= '9' && digits < 18; p++, digits++)
            v += (*p - '0') * (part /= 10);
    *s = p, *out = v;
    return true;
}
static void copy(char *to, const char *from, int n) {
    for (int i = 0; i < n; i++) to[i] = from[i];
    to[n] = 0;
}
static bool line(const char *s, const char *end, Emote *e) {
    *e = (Emote){ .volume = 100 };
    for (int field = 0; s <= end; field++) {
        const char *to = s;
        while (to < end && *to != '|') to++;
        const char *next = to + 1;
        while (s < to && (*s == ' ' || *s == '\t')) s++;
        while (to > s && (to[-1] == ' ' || to[-1] == '\t')) to--;
        double a, b;
        if (field == 0) {
            if (!good_id(s, (int)(to - s)))
                return false;
            copy(e->id, s, (int)(to - s));
        } else if (field == 1) {
            int bytes = 0, letters = 0;     // UTF-8: at most 24 letters, never half of one
            for (; s + bytes < to; bytes++) {
                if ((s[bytes] & 0xC0) != 0x80 && ++letters > 24)
                    break;
                if ((uint8_t)s[bytes] < 32 || bytes >= 48)
                    return false;
            }
            copy(e->name, s, bytes);
        } else if (begins(&s, to, "music=")) {
            if (!good_file(s, (int)(to - s)))
                return false;
            copy(e->music, s, (int)(to - s));
        } else if (begins(&s, to, "loop=")) {
            if (!number(&s, to, &a) || s == to || *s++ != '-' || !number(&s, to, &b) || s != to || !(b > a) || b > 600)
                return false;
            e->loop_from = (uint32_t)(a * RATE + 0.5), e->loop_to = (uint32_t)(b * RATE + 0.5);
        } else if (begins(&s, to, "volume=")) {
            if (!number(&s, to, &a) || s != to)
                return false;
            e->volume = a > 100 ? 100 : (int)a;
        } else if (s != to) {
            return false;
        }
        s = next;
    }
    if (!e->name[0])
        copy(e->name, e->id, 24);
    return true;
}

static void read_list(void) {
    static char text[LIST_BYTES];
    File f;
    int64_t size = 0;
    pack_count = pack_bad_lines = 0, pack_problem = 0;
    uint32_t r = open_file(&f, &size, "list.txt", "");
    if (r) {
        KAE_LOG("emotes: kaegae/emotes/list.txt can't be opened (0x%x)", r);
        pack_problem = mounted ? "No emotes yet: there is no kaegae/emotes/list.txt on the SD card" : "No emotes: the SD card can't be read";
        return;
    }
    size_t n = read_file(f, 0, text, sizeof text);
    fs_close(f);
    bool cut = size > (int64_t)sizeof text;
    size_t s = n >= 3 && (uint8_t)text[0] == 0xEF && (uint8_t)text[1] == 0xBB && (uint8_t)text[2] == 0xBF ? 3 : 0;     // Notepad's mark
    for (int number = 1; s < n; number++) {
        size_t to = s;
        while (to < n && text[to] != '\n' && text[to] != '\r') to++;
        size_t first = s;
        while (first < to && (text[first] == ' ' || text[first] == '\t')) first++;
        if (first < to && text[first] != '#') {
            if (pack_count == MOST_EMOTES || (cut && to == n)) {
                KAE_LOG("emotes: list.txt is too long: only the first %d are used", pack_count);
                pack_bad_lines++;
                break;
            }
            Emote *e = &pack_emote[pack_count];
            if (line(text + first, text + to, e)) {
                uint8_t head[CLIP_HEAD];
                r = open_file(&f, &size, e->id, ".kemote");
                e->problem = r ? "its .kemote file is missing" : read_file(f, 0, head, sizeof head) == sizeof head && clip_head(head, size) ? 0
                             : "its .kemote file is damaged";
                if (!r)
                    fs_close(f);
                if (e->problem)
                    KAE_LOG("emotes: '%s': %s", e->id, e->problem);
                pack_count++;
            } else {
                KAE_LOG("emotes: line %d of list.txt isn't understood and is left out", number);
                pack_bad_lines++;
            }
        }
        s = to + (to + 1 < n && text[to] == '\r' && text[to + 1] == '\n' ? 2 : 1);
    }
    if (!pack_count)
        pack_problem = pack_bad_lines ? "No emotes: nothing in list.txt was understood" : "No emotes yet: list.txt is empty";
    KAE_LOG("emotes: %d in the list, %d lines not understood", pack_count, pack_bad_lines);
}

// ---- a dance ----
static void read_dance(Emote *e) {
    File f;
    int64_t size;
    pack_failed = pack_no_song = 0;
    SET(clip.frame, 0);
    if (open_file(&f, &size, e->id, ".kemote")) {
        pack_failed = "its .kemote file is missing";
    } else {
        size_t got = size <= CLIP_MOST ? read_file(f, 0, file, sizeof file) : 0;
        fs_close(f);
        if (!clip_parse(file, got))
            pack_failed = "its .kemote file is damaged";
    }
    e->problem = pack_failed;
}

// ---- its song: PCM, 48000 Hz, 16 bit, stereo ----
static void close_song(void) {
    if (song.open)
        fs_close(song.f);
    song.open = false;
}
static uint32_t u32(const uint8_t *p) { return p[0] | (uint32_t)p[1] << 8 | (uint32_t)p[2] << 16 | (uint32_t)p[3] << 24; }

static const char *open_song(const Emote *e) {
    int64_t size, at = 12;
    uint8_t b[32];
    if (open_file(&song.f, &size, e->music, ""))
        return "its music file is missing";
    song.open = true, song.unused = 0;
    if (read_file(song.f, 0, b, 12) != 12 || u32(b) != 0x46464952 || u32(b + 8) != 0x45564157)
        return "its music isn't a WAV file";
    bool format = false;
    for (int i = 0; i < 64 && at + 8 <= size && read_file(song.f, at, b, 8) == 8; i++) {
        uint32_t kind = u32(b), length = u32(b + 4);
        at += 8;
        if (kind == 0x20746D66) {           // "fmt "
            if (length < 16 || read_file(song.f, at, b, 16) != 16)
                break;
            uint32_t tag = u32(b) & 0xFFFF;
            if ((tag != 1 && tag != 0xFFFE) || u32(b) >> 16 != 2 || u32(b + 4) != RATE || u32(b + 12) != (16u << 16 | 4))
                return "its music must be a 48000 Hz, 16 bit, stereo WAV";
            format = true;
        } else if (kind == 0x61746164) {    // "data"
            int64_t bytes = at + length > size ? size - at : length;
            if (!format || bytes / 4 < SONG_LEAST)
                break;
            song.data = at, song.frames = bytes / 4 > SONG_MOST ? SONG_MOST : (uint32_t)(bytes / 4), song.at = 0;
            // a loop shorter than SONG_LEAST is no loop: it would be read a few samples at a time
            ring.from = e->loop_from, ring.to = e->loop_to >= SONG_LEAST && e->loop_to < song.frames ? e->loop_to : song.frames;
            if (ring.from + SONG_LEAST > ring.to)
                ring.from = 0;
            return 0;
        }
        at += length + (length & 1);
    }
    return "its music file is damaged";
}

static bool fill(void) {                    // one more bit of the song; false: the ring is full, or the file is gone
    uint32_t room = RING - (ring.wrote - GET(ring.took)), at = ring.wrote % RING, n = ring.to - song.at;
    n = n > CHUNK ? CHUNK : n;
    n = n > RING - at ? RING - at : n;
    if (room < n)
        return false;
    uint32_t got = (uint32_t)(read_file(song.f, song.data + (int64_t)song.at * 4, ring.frame[at], n * 4) / 4);
    if (!got) {
        KAE_LOG("emotes: the music can't be read any more");
        close_song();
        return false;
    }
    song.at += got;
    if (song.at >= ring.to)
        song.at = ring.from;
    SET(ring.wrote, ring.wrote + got);
    return true;
}

// ---- the thread ----
static void step(void) {
    static uint32_t doing;                  // the job whose song waits for the ring
    uint32_t asked = GET(job.asked);
    if (asked != job.done && doing != asked) {
        if (job.list) {
            read_list();                    // the song that is playing goes on: the wheel can be opened over a dance
        } else {
            SET(ring.song, 0);
            close_song();
            read_dance(&pack_emote[job.which]);
            if (!pack_failed && job.song && pack_emote[job.which].music[0]) {
                doing = asked;
                return;
            }
        }
        SET(job.done, asked);
    } else if (asked != job.done) {
        if (GET(ring.user))
            return;                         // the last song is still fading out
        doing = 0;
        const Emote *e = &pack_emote[job.which];
        ring.wrote = ring.took = 0;
        pack_no_song = open_song(e);
        while (!pack_no_song && ring.wrote < READY)
            if (!fill())
                pack_no_song = "its music file is damaged";
        if (pack_no_song) {
            close_song();
            KAE_LOG("emotes: '%s': %s", e->id, pack_no_song);
        } else {
            SET(ring.song, asked);
        }
        SET(job.done, asked);
    } else if (song.open) {
        while (fill())
            ;
        song.unused = GET(ring.user) ? 0 : song.unused + 1;
        if (song.unused > 200) {            // nobody has wanted it for two seconds
            SET(ring.song, 0);
            close_song();
        }
    }
}
static void reader(void *arg) {
    (void)arg;
    static uint64_t before;
    fs_never_abort_here(&before);
    for (;;) {
        step();
        os_sleep(10 * 1000000);
    }
}

bool pack_ready(void) { return GET(job.done) == GET(job.asked); }
void pack_list(void) {
    job.list = true;
    SET(job.asked, job.asked + 1);
}
uint32_t pack_fetch(int which, bool with_song) {
    job.list = false, job.which = which, job.song = with_song;
    SET(job.asked, job.asked + 1);
    return job.asked;
}

bool pack_start(void) {
    static Thread thread;
    static _Alignas(0x1000) uint8_t stack[0x4000];
    int r = os_thread(&thread, reader, 0, stack, sizeof stack, 16);
    if (r) {
        KAE_LOG("emotes: no thread for the SD card (0x%x)", r);
        return false;
    }
    os_thread_name(&thread, "kaeEmotesFiles");
    pack_list();
    os_thread_start(&thread);
    return true;
}
