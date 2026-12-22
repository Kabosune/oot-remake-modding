// Header of a module that the game's rtld loads from a subsdk slot.
//
// rtld reads the word at offset 4 to find MOD0, relocates the module, resolves its imports
// against the other modules (main, sdk, other subsdk) and calls DT_INIT (kp_module_init, set by
// the link command). MOD0's seventh word points at space rtld uses for its own record of the module.
//
// The six words after that came with newer SDKs: the part that is read-only after relocation (none
// here: start = end), the module's name and its build ID note. The game's rtld and sdk (1.1.1) use
// them only if the module's first word isn't 0, a newer kind of module. Ours is 0, so they stop after
// the seventh. The six are here for tools that read them without looking at the first word.

    .section .text.header, "ax", %progbits
    .global __kp_module_start
    .hidden __kp_module_start
__kp_module_start:
    .word   0
    .word   __kp_mod0 - __kp_module_start
    .ascii  "KAEGAE\0\0"

    .section .rodata.mod0, "a", %progbits
    .p2align 2
    .global __kp_mod0
    .hidden __kp_mod0
__kp_mod0:
    .ascii  "MOD0"
    .word   __kp_dynamic        - __kp_mod0
    .word   __kp_bss_start      - __kp_mod0
    .word   __kp_bss_end        - __kp_mod0
    .word   __kp_eh_hdr_start   - __kp_mod0
    .word   __kp_eh_hdr_end     - __kp_mod0
    .word   __kp_rtld_object    - __kp_mod0
    .word   __kp_data_start     - __kp_mod0      // read-only after relocation: start
    .word   __kp_data_start     - __kp_mod0      // ... and end
    .word   .Lname              - __kp_mod0
    .word   .Lname_end          - __kp_mod0
    .word   __kp_build_id_start - __kp_mod0
    .word   __kp_build_id_end   - __kp_mod0
.Lname:                             // 0, the length, the text and a 0 that isn't counted
    .word   0
    .word   .Lname_end - .Lname_text
.Lname_text:
    .ascii  "KaeGae"
.Lname_end:
    .byte   0

    .section .bss.rtld_object, "aw", %nobits
    .p2align 4
    .global __kp_rtld_object
    .hidden __kp_rtld_object
__kp_rtld_object:
    .space  0x400
