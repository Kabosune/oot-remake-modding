// What Core asks of the system directly: debug output and memory queries (supervisor calls).
#include "core.h"

void kp_debug_out(const char *s, size_t n) {
#if defined(KAE_NO_DEBUG_OUT) || defined(KAE_LOAD_ONLY)
    // Hardware test build: no svcOutputDebugString at all, in case the game isn't allowed it.
    (void)s;
    (void)n;
    return;
#endif
    register const char *x0 __asm__("x0") = s;
    register uint64_t x1 __asm__("x1") = n;
    __asm__ volatile("svc #0x27" : "+r"(x0), "+r"(x1) : : "x2", "x3", "x4", "x5", "x6", "x7", KAE_SVC_CHANGES);
}

typedef struct {
    uint64_t base, size;
    uint32_t state, attributes, permission, ipc, device, pad;
} region_t;

static int query(region_t *out, uintptr_t address) {
    register uintptr_t x0 __asm__("x0") = (uintptr_t)out;
    register uintptr_t x1 __asm__("x1");
    register uintptr_t x2 __asm__("x2") = address;
    __asm__ volatile("svc #0x6" : "+r"(x0), "=r"(x1), "+r"(x2) : : "x3", "x4", "x5", "x6", "x7", KAE_SVC_CHANGES);
    return (int)x0;
}

static bool get_info(uint64_t id0, uint64_t *out) {
#if defined(__aarch64__)
    register uint64_t x0 __asm__("x0");
    register uint64_t x1 __asm__("x1") = id0;
    register uint64_t x2 __asm__("x2") = 0;
    register uint64_t x3 __asm__("x3") = 0;
    __asm__ volatile("svc #0x29" : "=r"(x0), "+r"(x1), "+r"(x2), "+r"(x3) : : "x4", "x5", "x6", "x7", KAE_SVC_CHANGES);
    if ((uint32_t)x0 != 0)
        return false;
    *out = x1;
    return true;
#else
    (void)id0;
    (void)out;
    return false;
#endif
}

// The last region asked about is remembered: mods check many addresses in the same region.
static region_t cached;
static kp_lock_t lock;
// Longshot's svcQueryMemory (host/hos_svc.c) reports stack, image, heap and system regions, but
// omits nn::os::AllocateAddressRegion (e.g. Resource Memory at 0x7fxxxxxxxx) and Switch 2 VAMM
// (0x3000000000..0x5000000000), returning state=0 for all of them. Both lie inside the alias
// region [svcGetInfo(2), svcGetInfo(2) + svcGetInfo(3)) = [0x1000000000, 0x8000000000).
static bool longshot_checked, longshot_has_alias;
static uintptr_t longshot_alias_lo, longshot_alias_hi;

enum { CAN_READ = 1, CAN_WRITE = 2 };   // svcQueryMemory's permission bits

static bool allowed(uintptr_t address, size_t size, uint32_t want) {
    if (address < 0x10000 || address + size < address)
        return false;
    kp_lock(&lock);
    if (!longshot_checked) {
        longshot_checked = true;
        uint64_t lo = 0, span = 0;
        if (kp_is_longshot() && get_info(2, &lo) && get_info(3, &span) && lo >= 0x10000 && lo + span > lo) {
            longshot_alias_lo = (uintptr_t)lo;
            longshot_alias_hi = (uintptr_t)(lo + span);
            longshot_has_alias = true;
        }
    }
    if (longshot_has_alias && address >= longshot_alias_lo && address + size <= longshot_alias_hi) {
        kp_unlock(&lock);
        return true;
    }
    if (!(cached.size && address >= cached.base && address + size <= cached.base + cached.size)) {
        if (query(&cached, address) != 0)
            cached.size = 0;
    }
    bool ok = cached.size && cached.state != 0 && (cached.permission & want) == want &&
              address + size <= cached.base + cached.size;
    kp_unlock(&lock);
    return ok;
}

bool kp_readable(uintptr_t address, size_t size) { return allowed(address, size, CAN_READ); }
bool kp_writable(uintptr_t address, size_t size) { return allowed(address, size, CAN_READ | CAN_WRITE); }
