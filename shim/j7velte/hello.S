/* SPDX-License-Identifier: GPL-2.0-only
 * j7velte bring-up: prove that code runs at the S-Boot handoff address and
 * report what S-Boot actually passed.  No storage, no DECON programming,
 * no DSIM commands, no clock writes: only stores into the bootloader FB.
 */
.section .text.head, "ax"
.global _start
_start:
    b entry
    .long 0
    .quad 0x205000           /* Samsung legacy Image text_offset */
    .quad 0
    .quad 0
    .quad 0, 0, 0
    .byte 0x41, 0x52, 0x4d, 0x64
    .long 0

entry:
    msr daifset, #15
    mov x19, x0              /* FDT from bootloader */
    mrs x20, CurrentEL
    mrs x21, SCTLR_EL1
    mrs x22, MPIDR_EL1
    ldr x23, =0x3145544C4556374A /* "J7VELTE1" marker, little endian */
    /* Keep the status page inside S-Boot's reserved log area (j7velte:
     * sec_debug.base=0x100000@0x46e8e000, so the last page is 0x46f7f000). */
    mov x13, #0x46f70000
    add x13, x13, #0xf000
    mov x14, x13
    add x15, x13, #4096
zero_log:
    stp xzr, xzr, [x14], #16
    cmp x14, x15
    b.lo zero_log
    str x23, [x13, #0]
    adr x14, _start
    str x14, [x13, #8]       /* actual image address */
    str x19, [x13, #16]      /* FDT */
    str x20, [x13, #24]      /* CurrentEL */
    str x21, [x13, #32]      /* SCTLR_EL1 */
    str x22, [x13, #40]      /* MPIDR_EL1 */
    adr x14, hello_stack_top
    mov sp, x14
    mov x0, x13
    bl a5_hello
flush_status:
    mov x14, x13
    add x15, x13, #4096
1:
    dc cvac, x14
    add x14, x14, #32
    cmp x14, x15
    b.lo 1b
    dsb sy
halt:
    wfe
    b halt
    .ltorg

.section .data, "aw"
.balign 16
hello_stack:
    .space 4096
hello_stack_top:
