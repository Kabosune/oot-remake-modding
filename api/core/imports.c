// Finding the GOT slot main calls an import through, from main's own dynamic section.
#include "core.h"

typedef struct { int64_t tag; uint64_t value; } dyn_t;
typedef struct { uint32_t name; uint8_t info, other; uint16_t section; uint64_t value, size; } sym_t;
typedef struct { uint64_t where, info; int64_t addend; } rela_t;

enum { TAG_END = 0, TAG_PLT_SIZE = 2, TAG_STRINGS = 5, TAG_SYMBOLS = 6, TAG_RELA = 7, TAG_RELA_SIZE = 8, TAG_PLT_RELA = 23 };
enum { REL_ABS64 = 257, REL_GLOB_DAT = 1025, REL_JUMP_SLOT = 1026 };

static bool equal(const char *a, const char *b) {
    for (; *a == *b; a++, b++)
        if (!*a)
            return true;
    return false;
}

// A dynamic entry holds an offset before rtld relocates it and an address after.
static uint64_t offset_of(uintptr_t module, uint64_t v) {
    return v >= module ? v - module : v;
}

static uintptr_t *search(uintptr_t module, uint64_t table, uint64_t bytes, const sym_t *symbols, const char *strings,
                         const char *name) {
    const rela_t *r = (const rela_t *)(module + table);
    for (uint64_t i = 0; table && i < bytes / sizeof *r; i++) {
        uint32_t type = (uint32_t)r[i].info, index = (uint32_t)(r[i].info >> 32);
        if (!index || (type != REL_JUMP_SLOT && type != REL_GLOB_DAT && type != REL_ABS64))
            continue;
        if (symbols[index].section == 0 && equal(strings + symbols[index].name, name))
            return (uintptr_t *)(module + r[i].where);
    }
    return 0;
}

uintptr_t *kp_import_slot(const char *name) {
    // MOD0's place comes from the symbol pack (core.c checked that it is there): the word that points
    // to it is in main's code, which a console may not let us read.
    uintptr_t module = kp_main, mod0 = module + kp_build->mod0;
    const dyn_t *d = (const dyn_t *)(mod0 + *(const int32_t *)(mod0 + 4));
    uint64_t symbols = 0, strings = 0, rela = 0, rela_size = 0, plt = 0, plt_size = 0;
    for (int i = 0; i < 128 && d[i].tag != TAG_END; i++) {
        switch (d[i].tag) {
        case TAG_SYMBOLS:   symbols = offset_of(module, d[i].value); break;
        case TAG_STRINGS:   strings = offset_of(module, d[i].value); break;
        case TAG_RELA:      rela = offset_of(module, d[i].value); break;
        case TAG_PLT_RELA:  plt = offset_of(module, d[i].value); break;
        case TAG_RELA_SIZE: rela_size = d[i].value; break;
        case TAG_PLT_SIZE:  plt_size = d[i].value; break;
        }
    }
    if (!symbols || !strings)
        return 0;
    const sym_t *s = (const sym_t *)(module + symbols);
    const char *str = (const char *)(module + strings);
    uintptr_t *slot = search(module, plt, plt_size, s, str, name);
    return slot ? slot : search(module, rela, rela_size, s, str, name);
}

void *kp_wrap_import(const char *name, void *wrapper, void *own) {
    uintptr_t *slot = kp_import_slot(name);
    if (!slot)
        return 0;
    // The slot holds a pointer into main until the first call (the import is bound lazily): then
    // the real function is the one rtld gave this module. Anything else in the slot is another
    // module's hook, which stays in the chain.
    uintptr_t now = *slot;
    bool unbound = !now || (now >= kp_main && now < kp_main + kp_build->size);
    if (unbound && !own)
        return 0;   // nothing to call in its place
    // Expected to be writable (main binds its imports on their first call), but a write to a locked
    // slot would crash the game: go without the feature instead.
    if (!kp_writable((uintptr_t)slot, sizeof *slot)) {
        kp_logf("import %s left alone: its slot can't be written", name);
        return 0;
    }
    *slot = (uintptr_t)wrapper;
    return unbound ? own : (void *)now;
}
