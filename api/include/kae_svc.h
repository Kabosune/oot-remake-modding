// What a system call (svc) may change, for the inline asm of Core, the SDK and mods that make one.
//
// The compiler keeps values in registers across an svc unless it is told not to. A console's kernel
// comes back with x8-x17 cleared, and with v0-v7 and v16-v31 cleared when the thread was switched out
// during the call; emulators leave them alone, so a list that is too short only fails on a console.
// Source: Atmosphere, libmesosphere/source/arch/arm64/svc/kern_svc_handlers_asm.s (read 21 Dec 2026).
// It keeps x18, which is listed all the same: Nintendo's own kernel hasn't been checked.
//
// Every svc lists KAE_SVC_CHANGES, plus each of x1-x7 that isn't an operand. An argument register the
// call doesn't return anything in may change too: make it an in-out operand ("+r"), not an input.
// tests/test_kaegae_console.py checks the built modules.
#pragma once

#define KAE_SVC_CHANGES                                                                                 \
    "x8", "x9", "x10", "x11", "x12", "x13", "x14", "x15", "x16", "x17", "x18",                          \
    "v0", "v1", "v2", "v3", "v4", "v5", "v6", "v7",                                                     \
    "v16", "v17", "v18", "v19", "v20", "v21", "v22", "v23",                                             \
    "v24", "v25", "v26", "v27", "v28", "v29", "v30", "v31", "cc", "memory"
