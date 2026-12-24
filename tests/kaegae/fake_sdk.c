// A stand-in for the system's sdk module: the functions Core and the test mods import, with
// made-up behaviour the test can steer and read back. Nothing here comes from the system.
#include <stddef.h>
#include <stdint.h>

#define EXPORT __attribute__((visibility("default")))

static int same(const char *a, const char *b) {
    for (; *a == *b; a++, b++)
        if (!*a)
            return 1;
    return 0;
}

// ---- the clock: the test's own (svc 0x1E in emu.py), at the speed this system has ----
EXPORT int64_t _ZN2nn2os13GetSystemTickEv(void) {
    register int64_t x0 __asm__("x0");
    __asm__ volatile("svc #0x1e" : "=r"(x0) : : "x1", "x2", "x3", "x4", "x5", "x6", "x7", "x8", "x9", "x10", "x11", "x12", "x13", "x14", "x15", "x16",
                     "x17", "x18", "cc", "memory");
    return x0;
}
EXPORT int64_t sdk_tick_frequency = 31250000;
EXPORT int64_t _ZN2nn2os22GetSystemTickFrequencyEv(void) { return sdk_tick_frequency; }

// ---- controllers ----
typedef struct {
    int64_t sample;
    uint64_t buttons;
    int32_t lx, ly, rx, ry;
    uint32_t attributes, pad;
} npad_state_t;

EXPORT uint64_t sdk_buttons;                     // what the controllers report
EXPORT int32_t sdk_lx, sdk_ly, sdk_rx, sdk_ry;
EXPORT int sdk_style_calls, sdk_state_calls;

static int fill(npad_state_t *out, int count) {
    sdk_state_calls++;
    int n = count < 3 ? count : 3;
    for (int i = 0; i < n; i++)
        out[i] = (npad_state_t){ 100 - i, sdk_buttons, sdk_lx, sdk_ly, sdk_rx, sdk_ry, 1, 0 };
    return n;
}

EXPORT int _ZN2nn3hid13GetNpadStatesEPNS0_16NpadFullKeyStateEiRKj(npad_state_t *o, int n, const uint32_t *id) { (void)id; return fill(o, n); }
EXPORT int _ZN2nn3hid13GetNpadStatesEPNS0_17NpadHandheldStateEiRKj(npad_state_t *o, int n, const uint32_t *id) { (void)id; return fill(o, n); }
EXPORT int _ZN2nn3hid13GetNpadStatesEPNS0_16NpadJoyDualStateEiRKj(npad_state_t *o, int n, const uint32_t *id) { (void)id; return fill(o, n); }
#ifndef OLD_SDK   // a system that lacks some of the names Core hopes for
EXPORT int _ZN2nn3hid13GetNpadStatesEPNS0_16NpadJoyLeftStateEiRKj(npad_state_t *o, int n, const uint32_t *id) { (void)id; return fill(o, n); }
EXPORT int _ZN2nn3hid13GetNpadStatesEPNS0_17NpadJoyRightStateEiRKj(npad_state_t *o, int n, const uint32_t *id) { (void)id; return fill(o, n); }
EXPORT uint32_t _ZN2nn3hid15GetNpadStyleSetERKj(const uint32_t *id) {
    sdk_style_calls++;
    return *id == 0x20 ? 2 : 1;
}
#endif

// The keyboard: like the system's, a read before InitializeKeyboard is an error (the real one
// stops the game); here it is counted, and must stay 0.
#ifndef OLD_SDK
typedef struct { int64_t sample; uint32_t modifiers, attributes; uint64_t keys[4]; } keyboard_state_t;
EXPORT uint64_t sdk_keys[4];
EXPORT int sdk_keyboard_inits, sdk_keyboard_reads, sdk_keyboard_early_reads;
EXPORT void _ZN2nn3hid18InitializeKeyboardEv(void) { sdk_keyboard_inits++; }
EXPORT void _ZN2nn3hid16GetKeyboardStateEPNS0_13KeyboardStateE(keyboard_state_t *out) {
    if (!sdk_keyboard_inits) {
        sdk_keyboard_early_reads++;
        return;
    }
    sdk_keyboard_reads++;
    *out = (keyboard_state_t){ 1, 0, 0, { sdk_keys[0], sdk_keys[1], sdk_keys[2], sdk_keys[3] } };
}
#endif

typedef struct {
    int64_t delta_time, sample;
    float acceleration[3], angular_velocity[3], angle[3], direction[9];
    uint32_t attributes, pad;
} six_axis_state_t;

EXPORT int _ZN2nn3hid22GetSixAxisSensorStatesEPNS0_18SixAxisSensorStateEiRKNS0_19SixAxisSensorHandleE(
        six_axis_state_t *out, int count, const uint32_t *handle) {
    (void)handle;
    if (count < 1)
        return 0;
    *out = (six_axis_state_t){ 0 };
    out->acceleration[2] = -1.0f;
    for (int i = 0; i < 9; i++)
        out->direction[i] = 0.5f + (float)i;
    return 1;
}

typedef struct {
    int64_t sample;
    int32_t x, y, dx, dy, wheel_x, wheel_y;
    uint32_t buttons, attributes;
} mouse_state_t;

EXPORT int _ZN2nn3hid14GetMouseStatesEPNS0_10MouseStateEi(mouse_state_t *out, int count) {
    if (count < 1)
        return 0;
    *out = (mouse_state_t){ 1, 640, 360, 0, 0, 0, 0, 0, 2 };
    return 1;
}

// ---- NVN: just enough to see what Core draws ----
typedef struct { int x, y, w, h; uint32_t rgb; } rect_t;
EXPORT rect_t sdk_rects[16384];         // the clears of the newest frame, with their scissor
EXPORT int sdk_rect_count, sdk_submits, sdk_presents, sdk_other_hook_calls;
static int scissor[4];

static void nothing(void) {}
static int yes(void) { return 1; }
// Command memory, counted the way NVN would: each clear with its scissor costs RECT_COST bytes.
#define RECT_COST 72
static size_t command_left;
EXPORT int sdk_overruns;               // clears recorded with no command memory left: must stay 0
static void add_command(void *cmd, const void *pool, long offset, size_t size) { (void)cmd; (void)pool; (void)offset; command_left = size; }
__attribute__((unused)) static size_t command_free(const void *cmd) { (void)cmd; return command_left; }
__attribute__((unused)) static size_t control_free(const void *cmd) { (void)cmd; return 0x800; }
static void set_scissor(void *cmd, int x, int y, int w, int h) {
    (void)cmd;
    scissor[0] = x; scissor[1] = y; scissor[2] = w; scissor[3] = h;
}
static void clear(void *cmd, int index, const float *rgba, int mask) {
    (void)cmd; (void)index; (void)mask;
    if (command_left < RECT_COST)
        sdk_overruns++;
    else
        command_left -= RECT_COST;
    if (sdk_rect_count < 16384)
        sdk_rects[sdk_rect_count++] = (rect_t){ scissor[0], scissor[1], scissor[2], scissor[3],
            ((uint32_t)(rgba[0] * 255.0f + 0.5f) << 16) | ((uint32_t)(rgba[1] * 255.0f + 0.5f) << 8) | (uint32_t)(rgba[2] * 255.0f + 0.5f) };
}
static void begin(void *cmd) { (void)cmd; sdk_rect_count = 0; }
static uint64_t end(void *cmd) { (void)cmd; return 0x1234; }
static void submit(void *queue, int count, const uint64_t *handles) { (void)queue; (void)count; (void)handles; sdk_submits++; }
static void present(void *queue, void *window, int index) { (void)queue; (void)window; (void)index; sdk_presents++; }
static int width(const void *t) { (void)t; return 1280; }
static int height(const void *t) { (void)t; return 720; }
static int origin(const void *d) { (void)d; return 0; }   // lower left, so Core has to flip y

static void *getproc(void *device, const char *name) {
    (void)device;
    static const struct { const char *name; void *fn; } table[] = {
        { "nvnDeviceInitialize", yes }, { "nvnWindowBuilderSetTextures", nothing }, { "nvnQueuePresentTexture", present },
        { "nvnMemoryPoolBuilderSetDefaults", nothing }, { "nvnMemoryPoolBuilderSetDevice", nothing },
        { "nvnMemoryPoolBuilderSetFlags", nothing }, { "nvnMemoryPoolBuilderSetStorage", nothing },
        { "nvnMemoryPoolInitialize", yes }, { "nvnCommandBufferInitialize", yes },
        { "nvnCommandBufferAddCommandMemory", add_command }, { "nvnCommandBufferAddControlMemory", nothing },
        { "nvnCommandBufferBeginRecording", begin }, { "nvnCommandBufferEndRecording", end },
        { "nvnCommandBufferSetRenderTargets", nothing }, { "nvnCommandBufferSetScissor", set_scissor },
        { "nvnCommandBufferClearColor", clear }, { "nvnQueueSubmitCommands", submit },
        #ifndef OLD_SDK
        { "nvnCommandBufferGetCommandMemoryFree", command_free }, { "nvnCommandBufferGetControlMemoryFree", control_free },
#endif
        { "nvnTextureGetWidth", width }, { "nvnTextureGetHeight", height }, { "nvnDeviceGetWindowOriginMode", origin },
    };
    for (size_t i = 0; i < sizeof table / sizeof *table; i++)
        if (same(name, table[i].name))
            return table[i].fn;
    return 0;
}

EXPORT void *nvnBootstrapLoader(const char *name) {
    return same(name, "nvnDeviceGetProcAddress") ? (void *)getproc : getproc(0, name);
}

// Another module's hook on main's nvnBootstrapLoader slot, in place before Core starts.
EXPORT void *sdk_other_hook(const char *name) {
    sdk_other_hook_calls++;
    return nvnBootstrapLoader(name);
}

// ---- files: the SD card holds the settings file, in memory, and more files that can only be read ----
#ifndef OLD_SDK   // the old system has no file functions at all
typedef struct { void *handle; } file_t;
EXPORT char sdk_file[16384];
EXPORT int sdk_file_len = -1;            // -1: no file yet
EXPORT struct { char path[96]; const char *data; int64_t size; } sdk_extra[80];      // the other files; a test fills them in
EXPORT int sdk_extra_count, sdk_extra_open, sdk_extra_broken;     // how many are open now; 1: every read of them fails
EXPORT int sdk_mounts, sdk_writes, sdk_auto_abort = 1, sdk_mount_result;
EXPORT int sdk_never_aborts, sdk_aborts;   // mod threads that switched it off for themselves; missing files that would have stopped the game
static const char settings_path[] = "kaesd:/kaegae/settings.txt";
EXPORT uint32_t _ZN2nn2fs19MountSdCardForDebugEPKc(const char *name) { (void)name; sdk_mounts++; return (uint32_t)sdk_mount_result; }
EXPORT int sdk_cache_mounts, sdk_cache_index = -1;
EXPORT uint32_t _ZN2nn2fs17MountCacheStorageEPKci(const char *name, int index) { (void)name; sdk_cache_mounts++; sdk_cache_index = index; return 0; }
EXPORT uint32_t _ZN2nn2fs15CreateDirectoryEPKc(const char *path) { (void)path; return 0x402; }
EXPORT uint32_t _ZN2nn2fs10CreateFileEPKcl(const char *path, long size) {
    if (!same(path, settings_path) || sdk_file_len >= 0)
        return 0x402;
    sdk_file_len = (int)size;
    return 0;
}
EXPORT uint32_t _ZN2nn2fs8OpenFileEPNS0_10FileHandleEPKci(file_t *out, const char *path, int mode) {
    for (int i = 0; i < sdk_extra_count; i++)
        if (same(path, sdk_extra[i].path)) {
            out->handle = (void *)(uintptr_t)(i + 2);
            sdk_extra_open++;
            return 0;
        }
    if (!same(path, settings_path) || sdk_file_len < 0) {
        sdk_aborts += sdk_auto_abort && !sdk_never_aborts;
        return 0x202;   // path not found
    }
    (void)mode;
    out->handle = (void *)1;
    return 0;
}
EXPORT uint32_t _ZN2nn2fs8ReadFileEPmNS0_10FileHandleElPvm(unsigned long *got, file_t f, long at, void *to, unsigned long size) {
    int extra = (int)(uintptr_t)f.handle - 2;
    const char *from = extra >= 0 ? sdk_extra[extra].data : sdk_file;
    long len = extra >= 0 ? sdk_extra[extra].size : sdk_file_len;
    if (extra >= 0 && sdk_extra_broken)
        return 0x202;
    unsigned long n = 0;
    for (; n < size && at + (long)n < len; n++)
        ((char *)to)[n] = from[at + n];
    *got = n;
    return 0;
}
EXPORT uint32_t _ZN2nn2fs11SetFileSizeENS0_10FileHandleEl(file_t f, long size) {
    (void)f;
    if (size < 0 || size > (long)sizeof sdk_file)
        return 0x1;
    sdk_file_len = (int)size;
    return 0;
}
EXPORT uint32_t _ZN2nn2fs9WriteFileENS0_10FileHandleElPKvmRKNS0_11WriteOptionE(file_t f, long at, const void *from, unsigned long size,
                                                                            const int *option) {
    (void)f; (void)option;
    if (at + (long)size > (long)sizeof sdk_file)
        return 0x1;
    for (unsigned long i = 0; i < size; i++)
        sdk_file[at + i] = ((const char *)from)[i];
    if (at + (long)size > sdk_file_len)
        sdk_file_len = (int)(at + (long)size);
    sdk_writes++;
    return 0;
}
EXPORT void _ZN2nn2fs9CloseFileENS0_10FileHandleE(file_t f) { sdk_extra_open -= (uintptr_t)f.handle >= 2; }
EXPORT uint32_t _ZN2nn2fs11GetFileSizeEPlNS0_10FileHandleE(long *out, file_t f) {
    int extra = (int)(uintptr_t)f.handle - 2;
    *out = extra >= 0 ? sdk_extra[extra].size : sdk_file_len;
    return 0;
}
EXPORT void _ZN2nn2fs19SetEnabledAutoAbortEb(int on) { sdk_auto_abort = on; }
EXPORT void _ZN2nn2fs23ScopedAutoAbortDisablerC1Ev(uint64_t *before) { *before = 1; sdk_never_aborts++; }
#endif

// ---- threads and an audio stream, for the mods that have them (tests/test_emotes.py runs the threads itself, a turn at a time) ----
#ifdef WITH_STREAMS
EXPORT struct { void (*fn)(void *); void *arg; char *stack; size_t size; int priority, started; void *thread; } sdk_threads[4];
EXPORT int sdk_thread_count, sdk_thread_result, sdk_stream_result;
EXPORT int _ZN2nn2os12CreateThreadEPNS0_10ThreadTypeEPFvPvES3_S3_mi(void *t, void (*fn)(void *), void *arg, void *stack, size_t size, int priority) {
    if (sdk_thread_result || sdk_thread_count == 4 || (uintptr_t)stack & 0xFFF || size & 0xFFF)
        return sdk_thread_result ? sdk_thread_result : 0x1;
    sdk_threads[sdk_thread_count].fn = fn, sdk_threads[sdk_thread_count].arg = arg, sdk_threads[sdk_thread_count].stack = stack;
    sdk_threads[sdk_thread_count].size = size, sdk_threads[sdk_thread_count].priority = priority, sdk_threads[sdk_thread_count++].thread = t;
    return 0;
}
EXPORT void _ZN2nn2os11StartThreadEPNS0_10ThreadTypeE(void *t) {
    for (int i = 0; i < sdk_thread_count; i++)
        if (sdk_threads[i].thread == t)
            sdk_threads[i].started = 1;
}
EXPORT void _ZN2nn2os20SetThreadNamePointerEPNS0_10ThreadTypeEPKc(void *t, const char *name) { (void)t; (void)name; }
EXPORT void _ZN2nn2os11SleepThreadENS_8TimeSpanE(int64_t ns) { (void)ns; }

EXPORT int16_t sdk_sound[1 << 14][2];          // what was written to the stream, round and round
EXPORT unsigned sdk_sound_count;
EXPORT int sdk_stream_room, sdk_stream_queued, sdk_stream_opens;
EXPORT int _ZN2nn5audio29GetDefaultVirtualOutputDeviceEPNS0_15AudioDeviceNameE(char *name) { name[0] = 'd'; return 0; }
EXPORT int _ZN2nn5audio16OpenOutputStreamEPNS0_16OutputStreamTypeEPNS_2os11SystemEventEPvmRKNS0_15AudioDeviceNameERKNS0_12StreamFormatEii(
        void *stream, void *event, void *buffer, size_t size, const char *device, const int *format, int frames, int start_at) {
    (void)stream; (void)event;
    if (sdk_stream_result)
        return sdk_stream_result;
    if (!buffer || (uintptr_t)buffer & 0xFFF || size < (size_t)frames * 4 || device[0] != 'd' || format[0] != 2 || format[1] != 2 || format[2] != 48000 || start_at > frames)
        return 0x99;
    sdk_stream_room = frames, sdk_stream_opens++;
    return 0;
}
EXPORT int _ZN2nn5audio17StartOutputStreamEPNS0_16OutputStreamTypeE(void *s) { (void)s; return 0; }
EXPORT void _ZN2nn5audio17CloseOutputStreamEPNS0_16OutputStreamTypeE(void *s) { (void)s; }
EXPORT int _ZN2nn5audio29GetOutputStreamFreeFrameCountEPKNS0_16OutputStreamTypeE(const void *s) { (void)s; return sdk_stream_room - sdk_stream_queued; }
EXPORT int _ZN2nn5audio17WriteOutputStreamEPNS0_16OutputStreamTypeEPKvi(void *s, const int16_t *from, int n) {
    (void)s;
    if (n > sdk_stream_room - sdk_stream_queued)
        n = sdk_stream_room - sdk_stream_queued;
    for (int i = 0; i < n; i++, sdk_sound_count++)
        sdk_sound[sdk_sound_count % (1 << 14)][0] = from[2 * i], sdk_sound[sdk_sound_count % (1 << 14)][1] = from[2 * i + 1];
    sdk_stream_queued += n;
    return n;
}
#endif
