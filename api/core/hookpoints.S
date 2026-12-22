// KaeGae hook points: small patches to main that call into the module.
//
// Each hook point jumps from a site in main to a stub here. The stub loads a function pointer from
// KP_HOOK_SLOTS (written by the module at start) and, when it isn't zero, calls it; then it runs
// the instruction the jump replaced and goes back. Without the module the stubs do nothing.
//
//   slot 0  movement update   f_82c415e0's second instruction (its first belongs to FPV Drone,
//                              whose stub comes back here). Runs for every physics actor every
//                              frame, on the game's thread; x0 = the actor. Only the arguments
//                              (x0-x8, q0-q7) and the signed return address in x30 are live.
//   slot 1  camera view       (0.8) f_804e48c0+0x830, after it has written a view's matrix (and
//                              clear of Longshot's camera.view hook site at +0x7a8). x19 = camera,
//                              x20 = view. Mid-function, so every register is live: the stub keeps
//                              x16 and x30 and the module's entry (core/view_entry.S) the rest. The
//                              stub hands camera and view over on the stack, not in x19 and x20: a
//                              recompiler that trusts the calling convention (Longshot from v4.2.0)
//                              doesn't promise a callee x19-x28.
//
// When what a stub hands over changes, KP_HOOK_SLOTS moves as well (symbols/, api/DESIGN.md): the stubs
// of an older Core's patch then find an empty slot and never call this Core.
//
// Each stub has the tag just before it, so the module can tell its own stub from someone else's.

    .section .text.hook, "ax"
    .p2align 2

    .ascii  "KPHOOK03"               // the module checks this tag before it writes the slot

    .global kp_hook_move
kp_hook_move:
    adrp    x16, KP_HOOK_SLOTS
    ldr     x16, [x16, :lo12:KP_HOOK_SLOTS]
    cbz     x16, 9f
    stp     x29, x30, [sp, #-0xe0]!
    mov     x29, sp
    stp     x0, x1, [sp, #0x10]
    stp     x2, x3, [sp, #0x20]
    stp     x4, x5, [sp, #0x30]
    stp     x6, x7, [sp, #0x40]
    str     x8, [sp, #0x50]
    stp     q0, q1, [sp, #0x60]
    stp     q2, q3, [sp, #0x80]
    stp     q4, q5, [sp, #0xa0]
    stp     q6, q7, [sp, #0xc0]
    blr     x16                      // (actor)
    ldp     q6, q7, [sp, #0xc0]
    ldp     q4, q5, [sp, #0xa0]
    ldp     q2, q3, [sp, #0x80]
    ldp     q0, q1, [sp, #0x60]
    ldr     x8, [sp, #0x50]
    ldp     x6, x7, [sp, #0x40]
    ldp     x4, x5, [sp, #0x30]
    ldp     x2, x3, [sp, #0x20]
    ldp     x0, x1, [sp, #0x10]
    ldp     x29, x30, [sp], #0xe0
9:  str     d10, [sp, #-0x80]!       // the replaced instruction
    b       MOVE_SECOND_RET

    .ascii  "KPHOOK03"
    .global kp_hook_view
kp_hook_view:
    stp     x16, x30, [sp, #-0x20]!
    stp     x19, x20, [sp, #0x10]    // camera, view: kp_view_entry reads them here
    adrp    x16, KP_HOOK_SLOTS
    ldr     x16, [x16, :lo12:KP_HOOK_SLOTS + 8]
    cbz     x16, 9f
    blr     x16                      // ([sp, #0x10] = camera, [sp, #0x18] = view)
9:  ldp     x16, x30, [sp], #0x20
    ldrb    w8, [x22, #0x54]         // the replaced instruction
    b       KP_HOOK_VIEW_RET

    // slot 2  pouch equip       (0.9) PouchEquip's second instruction, after its pacibsp (so lr is
    //                            signed). x0 = PouchMgr, x1 = name, w2 = mode, w3 = flag. The
    //                            module gets them and lr in x4 (still signed: core/pouch.c strips
    //                            it) and returns nonzero to skip the game's equip.
    .ascii  "KPHOOK03"
    .global kp_hook_equip
kp_hook_equip:
    adrp    x16, KP_HOOK_SLOTS
    ldr     x16, [x16, :lo12:KP_HOOK_SLOTS + 16]
    cbz     x16, 9f
    stp     x29, x30, [sp, #-0x30]!
    stp     x0, x1, [sp, #0x10]
    stp     x2, x3, [sp, #0x20]
    mov     x4, x30
    blr     x16                      // (pouch, name, mode, flag, lr) -> skip?
    mov     w16, w0
    ldp     x2, x3, [sp, #0x20]
    ldp     x0, x1, [sp, #0x10]
    ldp     x29, x30, [sp], #0x30
    cbz     w16, 9f
    autibsp                          // PouchEquip's own pacibsp signed lr: return from it
    ret
9:  sub     sp, sp, #0x180           // the replaced instruction
    b       HOOK_EQUIP_RET
