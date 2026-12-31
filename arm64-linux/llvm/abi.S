// Freestanding AArch64 routines used by LLVM for non-inlined memory operations.
.text
.p2align 4
.global memcpy, memmove, memset, memcmp
memmove:
    cmp x0, x1
    b.ls memcpy
    sub x3, x0, x1
    cmp x3, x2
    b.hs memcpy
1:  subs x2, x2, #1
    b.lo 2f
    ldrb w4, [x1, x2]
    strb w4, [x0, x2]
    b 1b
2:  ret
memcpy:
    mov x3, x0
1:  cmp x2, #64
    b.lo 2f
    ldp q0, q1, [x1], #32
    ldp q2, q3, [x1], #32
    stp q0, q1, [x3], #32
    stp q2, q3, [x3], #32
    sub x2, x2, #64
    b 1b
2:  cmp x2, #8
    b.lo 3f
    ldr x4, [x1], #8
    str x4, [x3], #8
    sub x2, x2, #8
    b 2b
3:  cbz x2, 4f
    ldrb w4, [x1], #1
    strb w4, [x3], #1
    sub x2, x2, #1
    b 3b
4:  ret
memset:
    mov x3, x0
    dup v0.16b, w1
1:  cmp x2, #64
    b.lo 2f
    stp q0, q0, [x3], #32
    stp q0, q0, [x3], #32
    sub x2, x2, #64
    b 1b
2:  cmp x2, #8
    b.lo 3f
    str d0, [x3], #8
    sub x2, x2, #8
    b 2b
3:  cbz x2, 4f
    strb w1, [x3], #1
    sub x2, x2, #1
    b 3b
4:  ret
memcmp:
1:  cbz x2, 2f
    ldrb w3,[x0],#1
    ldrb w4,[x1],#1
    subs x2,x2,#1
    cmp w3,w4
    b.eq 1b
    cset w0,hi
    cset w1,lo
    sub w0,w0,w1
    ret
2:  mov w0,wzr
    ret
