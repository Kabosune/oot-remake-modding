// Emotes: what its parts offer each other. y is up, metres and seconds, right-handed.
#pragma once
#include <kaegae.h>
#include <stdbool.h>
#include <stdint.h>

typedef struct { float x, y, z; } V3;
typedef struct { float x, y, z, w; } Quat;

// ---- clip.c: the emote, read from the SD card once ----
enum { CLIP_BONES = 50 };                   // LinkRest's order: 20 body bones, 30 finger bones
typedef struct { int16_t turn[CLIP_BONES][4]; float move[3], foot[2][3]; } ClipFrame;   // turns from the T pose; places in leg lengths
typedef struct { const ClipFrame *frame; int frames, loop_from; float fps; bool loops; char name[32]; } Clip;
extern Clip clip;                           // frame == 0: there is none
bool clip_load(void);
bool clip_parse(const void *data, size_t size);          // checks everything, then points `clip` into data
bool clip_at(float seconds, int *a, int *b, float *mix); // the two frames around that moment; false: the emote is over

// ---- pose.c: the emote on Link's bones ----
bool pose_init(void);
const char *pose_take(void *actor);         // puts our function into Link's model; null, or why it can't
void pose_show(float seconds, float weight);             // what his bones do from now on; weight 0 = the game's own pose
bool pose_release(void *actor);             // the model is the game's alone again; true when nothing is left to do
void pose_forget(void);                     // Link was made again: his old model isn't ours to touch any more
typedef struct { uint32_t count; V3 ankle[2], hips, head; float toe[2], wrong, us; } PoseSeen;  // from the finished matrices, relative to where he stands
extern volatile PoseSeen pose_seen;         // wrong: the largest angle, in degrees, between a bone as asked for and as it ended up

uint64_t os_tick(void) __asm__("_ZN2nn2os13GetSystemTickEv");
int64_t os_tick_frequency(void) __asm__("_ZN2nn2os22GetSystemTickFrequencyEv");
extern float tick_seconds;                  // 31.25 MHz here, but the system is asked
