// SPDX-License-Identifier: GPL-3.0-only
// Emotes: what its parts offer each other. y is up, metres and seconds, right-handed.
#pragma once
#include <kaegae.h>
#include <stdbool.h>
#include <stdint.h>

typedef struct { float x, y, z; } V3;
typedef struct { float x, y, z, w; } Quat;

// ---- clip.c: the dance that is loaded ----
enum { CLIP_BONES = 50 };                   // BONE_NAMES' order: 20 body bones, 30 finger bones
enum { CLIP_HEAD = 56, CLIP_MOST = 1 << 20 };            // a megabyte is over a minute at 30 frames a second
typedef struct { int16_t turn[CLIP_BONES][4]; float move[3], foot[2][3]; } ClipFrame;   // turns from the T pose; places in leg lengths
typedef struct { const ClipFrame *frame; int frames, loop_from; float fps; bool loops; } Clip;
extern Clip clip;                           // frame == 0: there is none
bool clip_head(const void *data, int64_t file_size);     // could a file of that size that begins like this be a clip?
bool clip_parse(const void *data, size_t size);          // checks everything, then points `clip` into data
bool clip_at(float seconds, int *a, int *b, float *mix); // the two frames around that moment; false: the dance is over

// ---- pack.c: the emotes on the SD card. Its own thread does all the reading, so the game never waits for the card ----
enum { MOST_EMOTES = 64, RATE = 48000 };
typedef struct {
    char id[25], name[49], music[61];       // music: empty for none
    uint32_t loop_from, loop_to;            // the song's loop, in samples; loop_to 0: the whole file
    int volume;                             // percent
    const char *problem;                    // why it can't be danced, or null
} Emote;
extern Emote pack_emote[MOST_EMOTES];       // only read these while pack_ready()
extern int pack_count, pack_bad_lines;
extern const char *pack_problem;            // the whole list: missing, empty; or null
bool pack_start(void);
bool pack_ready(void);                      // what was asked for last is done
void pack_list(void);                       // reads the list again
uint32_t pack_fetch(int which, bool song);  // loads a dance into `clip` and begins its song. Returns the song's number for music_play
extern const char *pack_failed, *pack_no_song;           // how the last pack_fetch went: null is fine

// The song on its way from pack.c to music.c: about 2.7 seconds of it
enum { RING = 1 << 17 };                    // stereo frames
typedef struct {
    int16_t frame[RING][2];
    uint32_t wrote, took;                   // counted up for ever; only pack.c writes `wrote`, only music.c `took`
    uint32_t song;                          // whose it is, 0: nobody's. pack.c
    uint32_t user;                          // the song music.c is playing from it, 0: none. While it isn't 0 the ring is left alone
    uint32_t from, to;                      // where the song loops
} Ring;
extern Ring ring;

// ---- music.c: an audio stream of our own, fed by its own thread ----
bool music_start(void);
void music_play(uint32_t song, int percent);
void music_stop(void);                      // fades out within a tenth of a second
void music_volume(int percent);             // the player's setting
void music_beat(void);                      // the game is running; without this for half a second it goes quiet by itself
bool music_time(double *seconds);           // which moment of the song file is heard now; false: nothing yet
bool music_failed(void);                    // there is no music at all
bool music_lost(void);                      // the song that was asked for has run dry and won't come back
typedef struct { uint32_t heard, holes, most_late; } MusicSeen;    // samples, times the card was too slow, most samples between two feeds
extern volatile MusicSeen music_seen;
void game_music_quiet(void);                // turns the game's own music down, and back. Any number of calls, the game's thread
void game_music_back(void);
int game_music_state(int *flags);           // for the log: how often it is asked to be quiet now, -1: never asked

// ---- wheel.c: choosing, and words on the screen ----
enum { SLOTS = 8 };
bool wheel_start(void);
void wheel_open(void);
void wheel_close(void);
bool wheel_is_open(void);
void wheel_page(void);
void wheel_point(int32_t x, int32_t y);     // the stick
int wheel_picked(void);                     // an index in pack_emote, -1: none
void toast(const char *a, const char *b, const char *c);  // joined, on the screen for a few seconds and in the log

// ---- pose.c: the dance on Link's bones ----
bool pose_init(void);
const char *pose_take(void *actor);         // puts our function into Link's model; null, or why it can't
void pose_show(float seconds, float weight);             // what his bones do from now on; weight 0 = the game's own pose
bool pose_release(void *actor);             // the model is the game's alone again; true when nothing is left to do
void pose_forget(void *actor);              // Link was made again: his old model isn't ours to touch any more. The new one is given back if it has our function
typedef struct { uint32_t count; V3 ankle[2], hips, head; float toe[2], wrong, us; } PoseSeen;  // from the finished matrices, relative to where he stands
extern volatile PoseSeen pose_seen;         // wrong: the largest angle, in degrees, between a bone as asked for and as it ended up

uint64_t os_tick(void) __asm__("_ZN2nn2os13GetSystemTickEv");
int64_t os_tick_frequency(void) __asm__("_ZN2nn2os22GetSystemTickFrequencyEv");
extern float tick_seconds;                  // 31.25 MHz here, but the system is asked

// ---- threads ----
typedef struct { _Alignas(16) uint8_t space[0x1000]; } Thread;     // the system's is smaller
int os_thread(Thread *t, void (*fn)(void *), void *arg, void *stack, size_t size, int priority) __asm__("_ZN2nn2os12CreateThreadEPNS0_10ThreadTypeEPFvPvES3_S3_mi");
void os_thread_start(Thread *t) __asm__("_ZN2nn2os11StartThreadEPNS0_10ThreadTypeE");
void os_thread_name(Thread *t, const char *name) __asm__("_ZN2nn2os20SetThreadNamePointerEPNS0_10ThreadTypeEPKc");
void os_sleep(int64_t nanoseconds) __asm__("_ZN2nn2os11SleepThreadENS_8TimeSpanE");
#define GET(v) __atomic_load_n(&(v), __ATOMIC_SEQ_CST)
#define SET(v, to) __atomic_store_n(&(v), (to), __ATOMIC_SEQ_CST)
