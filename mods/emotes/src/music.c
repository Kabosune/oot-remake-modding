// SPDX-License-Identifier: GPL-3.0-only
// Emotes: the song. An nn::audio output stream of our own next to the game's, and a thread that keeps about 60 ms queued in it. The
// samples come from the ring pack.c fills, so a slow SD card is heard as a short hole and never felt in the game.
#include "emotes.h"

#define WEAK __attribute__((weak))          // a system without them: dances stay silent
WEAK int stream_device(void *name) __asm__("_ZN2nn5audio29GetDefaultVirtualOutputDeviceEPNS0_15AudioDeviceNameE");
typedef struct { int sample, channels, rate; } Format;      // sample 2: 16 bit
WEAK int stream_open(void *stream, void *event, void *buffer, size_t size, const void *device, const Format *format, int frames, int start_at)
    __asm__("_ZN2nn5audio16OpenOutputStreamEPNS0_16OutputStreamTypeEPNS_2os11SystemEventEPvmRKNS0_15AudioDeviceNameERKNS0_12StreamFormatEii");
WEAK int stream_start(void *stream) __asm__("_ZN2nn5audio17StartOutputStreamEPNS0_16OutputStreamTypeE");
WEAK void stream_close(void *stream) __asm__("_ZN2nn5audio17CloseOutputStreamEPNS0_16OutputStreamTypeE");
WEAK int stream_free(const void *stream) __asm__("_ZN2nn5audio29GetOutputStreamFreeFrameCountEPKNS0_16OutputStreamTypeE");
WEAK int stream_write(void *stream, const void *frames, int count) __asm__("_ZN2nn5audio17WriteOutputStreamEPNS0_16OutputStreamTypeEPKvi");
WEAK void *aligned_alloc(size_t align, size_t size);

enum { ROOM = RATE / 10, QUEUED = RATE * 6 / 100, PIECE = RATE / 100, TICK_SHIFT = 10,
       DRY = 10, STUCK = 200 };             // pieces without a sample (0.1 s), looks at a stream that takes nothing (a second): the song is lost
#define IN (1.0f / (RATE * 0.01f))          // gain a sample: 10 ms to full
#define OUT (1.0f / (RATE * 0.10f))         // 100 ms to nothing

volatile MusicSeen music_seen;
static uint32_t want, want_percent, player_percent = 100, beat;
static uint64_t heard;                      // samples of the song heard (low half) and when that was, in ticks >> TICK_SHIFT
static int state;                           // of the stream: 0 not opened yet, 1 runs, -1 failed
static uint32_t lost;                       // the song that ran dry, or whose stream stopped: it doesn't come back
static bool begun;

static _Alignas(0x1000) uint8_t stream[0x1000];
static _Alignas(16) uint8_t event[0x100], device[0x200];

static int open_stream(void) {
    static const Format format = { 2, 2, RATE };
    size_t size = ((size_t)ROOM * 4 + 0x217F) & ~(size_t)0xFFF;
    if (!stream_device || !stream_open || !stream_start || !stream_close || !stream_free || !stream_write || !aligned_alloc) {
        KAE_LOG("emotes: no music: this system lacks an audio function");
        return -1;
    }
    void *buffer = aligned_alloc(0x1000, size);     // from the game's heap: the audio service gets it to itself
    if (!buffer) {
        KAE_LOG("emotes: no music: no memory");
        return -1;
    }
    stream_device(device);
    int r = stream_open(stream, event, buffer, size, device, &format, ROOM, ROOM - RATE / 200);
    if (!r && (r = stream_start(stream)))
        stream_close(stream);
    KAE_LOG(r ? "emotes: no music: the audio stream failed (0x%x)" : "emotes: audio stream open", r);
    return r ? -1 : 1;
}

static float full(void) {                   // loudness is felt as a square, about
    float v = (float)GET(player_percent) / 100;
    return v * v * (float)GET(want_percent) / 100;
}

static void lose(uint32_t song, const char *why) {
    if (GET(lost) != song)
        KAE_LOG("emotes: the song is lost: %s", why);
    SET(lost, song);
}

static void feed(void) {
    static int16_t piece[PIECE][2];
    static float gain;
    static uint32_t last_beat, idle, dry, stuck;
    static uint64_t beat_at, fed_at;
    uint64_t now = os_tick();
    if (GET(beat) != last_beat)
        last_beat = beat, beat_at = now;
    bool alive = (float)(now - beat_at) * tick_seconds < 0.5f;
    if (fed_at && ring.user) {
        uint32_t late = (uint32_t)((float)(now - fed_at) * tick_seconds * RATE);
        music_seen.most_late = late > music_seen.most_late ? late : music_seen.most_late;
    }
    fed_at = now;
    int queued = ROOM - stream_free(stream);
    if (ring.user && ++stuck > STUCK) {     // nothing was taken for a second: the pack's thread must not wait for it for ever
        lose(ring.user, "the audio stream takes nothing");
        SET(ring.user, 0);
    }
    while (queued + PIECE <= QUEUED) {
        uint32_t song = GET(want);
        if (!ring.user && song && song != lost && alive && GET(ring.song) == song) {
            SET(ring.user, song);           // both say what they do before they look at the other: one of them always sees it
            if (GET(ring.song) != song)
                SET(ring.user, 0);
            gain = 0, dry = stuck = 0;
        }
        if (!ring.user && ++idle > 100)     // silent for a second: nothing more needs to be fed
            return;
        float goal = ring.user && ring.user == song && song != lost && alive ? full() : 0;
        uint32_t have = ring.user ? GET(ring.wrote) - ring.took : 0, n = have < PIECE ? have : PIECE, at = ring.took;
        if (ring.user) {
            idle = 0;
            if (n < PIECE && goal > 0)
                music_seen.holes++;
            dry = n ? 0 : dry + 1;
            if (dry >= DRY && goal > 0)     // the card is far behind, or the file is gone
                lose(song, "the SD card doesn't keep up, or its file can't be read any more");
        }
        for (uint32_t i = 0; i < PIECE; i++) {
            gain = gain < goal ? (gain + IN > goal ? goal : gain + IN) : (gain - OUT < goal ? goal : gain - OUT);
            for (int k = 0; k < 2; k++)
                piece[i][k] = i < n ? (int16_t)((float)ring.frame[(at + i) % RING][k] * gain) : 0;
        }
        int wrote = stream_write(stream, piece, PIECE);
        if (wrote <= 0)
            return;
        stuck = 0;
        if (ring.user) {
            SET(ring.took, at + (n < (uint32_t)wrote ? n : (uint32_t)wrote));
            if (gain <= 0 && goal <= 0)
                SET(ring.user, 0);
        }
        queued += wrote;
    }
    uint32_t out = ring.user && ring.took > (uint32_t)queued ? ring.took - (uint32_t)queued : 0;
    music_seen.heard = out;
    __atomic_store_n(&heard, (uint64_t)out | (now >> TICK_SHIFT) << 32, __ATOMIC_RELEASE);
}

static void feeder(void *arg) {
    (void)arg;
    for (;;) {
        if (!state && GET(want))
            SET(state, open_stream());
        if (state > 0)
            feed();
        os_sleep(5 * 1000000);
    }
}

void music_play(uint32_t song, int percent) {
    want_percent = (uint32_t)percent;
    __atomic_store_n(&heard, 0, __ATOMIC_RELEASE);
    SET(want, song);
}
void music_stop(void) { SET(want, 0); }
void music_volume(int percent) { SET(player_percent, (uint32_t)percent); }
void music_beat(void) { SET(beat, beat + 1); }
bool music_failed(void) { return !begun || GET(state) < 0; }
bool music_lost(void) { return GET(want) && GET(lost) == GET(want); }

bool music_time(double *seconds) {
    uint64_t both = __atomic_load_n(&heard, __ATOMIC_ACQUIRE);
    uint32_t at = (uint32_t)both, song = GET(want);
    if (!at || !song || GET(ring.user) != song || GET(lost) == song)
        return false;
    float since = (float)((uint32_t)(os_tick() >> TICK_SHIFT) - (uint32_t)(both >> 32)) * (1 << TICK_SHIFT) * tick_seconds;
    if (!(since >= 0 && since < 0.05f))
        since = since > 0 ? 0.05f : 0;
    at += (uint32_t)(since * RATE);
    if (at >= ring.to)
        at = ring.from + (at - ring.to) % (ring.to - ring.from);
    *seconds = (double)at / RATE;
    return true;
}

bool music_start(void) {
    static Thread thread;
    static _Alignas(0x1000) uint8_t stack[0x4000];
    int r = os_thread(&thread, feeder, 0, stack, sizeof stack, 8);      // before the game's own threads: it is quickly done
    if (r) {
        KAE_LOG("emotes: no music: no thread for it (0x%x)", r);
        return false;
    }
    os_thread_name(&thread, "kaeEmotesMusic");
    os_thread_start(&thread);
    begun = true;
    return true;
}

// ---- the game's own music ----
// Its sound system turns groups of sounds down on request ("ducking"), with a count for each reason, so taking our request back never
// undoes somebody else's. The commands SeqOneShotRequestDucking and SeqOneShotReleaseDucking lead to these two (1.1.1); the reason is one
// of ManualDucking in Sound/Group/GroupSetting: "Dm: BGM mute (quick fade)", 0.2 s down and 2 s up again.
enum { SOUND_SYSTEM = 0x84ca06d0 - 0x80020000, REQUEST = 0x80d41a00 - 0x80020000, RELEASE = 0x81019230 - 0x80020000, DUCKING = 0x60 };
static const char QUIET[] = "Dm:Bgm\u30DF\u30E5\u30FC\u30C8(\u5373\u30D5\u30A7\u30FC\u30C9)";
static void *quiet_in;                      // the ducking manager that has our request
static void *quiet_reason;

static void *ptr_at(const void *p, int offset) {
    const char *a = (const char *)p + offset;
    return p && kae_readable(a, 8) ? *(void *const *)a : 0;
}
static void *ducking(void) { return ptr_at(ptr_at(ptr_at((char *)kae_game_base() + SOUND_SYSTEM, 0), 0), DUCKING); }

void game_music_quiet(void) {
    void *m = ducking();
    const char *name = QUIET;
    if (quiet_in || !m)
        return;
    quiet_reason = ((void *(*)(void *, const char *const *))(kae_game_base() + REQUEST))(m, &name);
    quiet_in = m;
}
void game_music_back(void) {
    void *m = __atomic_exchange_n(&quiet_in, (void *)0, __ATOMIC_ACQ_REL);
    const char *name = QUIET;
    if (m && m == ducking())                // another one: the sound system was made again, without our request
        ((void (*)(void *, const char *const *, bool))(kae_game_base() + RELEASE))(m, &name, false);
}
int game_music_state(int *flags) {
    char *r = quiet_reason;
    if (!r || !kae_readable(r + 0xE8, 12))
        return -1;
    *flags = *(uint8_t *)(r + 0xE8);
    return *(int *)(r + 0xF0);
}
