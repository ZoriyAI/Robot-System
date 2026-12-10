#include "user_abi.h"
#include "arch.h"

    .text
    .global arch_load_gdt
    .hidden arch_load_gdt
arch_load_gdt:
    lgdt (%rdi)
    pushq $KERNEL_CS
    leaq 1f(%rip), %rax
    pushq %rax
    lretq
1:
    movw $KERNEL_DS, %ax
    movw %ax, %ds
    movw %ax, %es
    movw %ax, %ss
    ltr %si
    retq

    .global arch_enter_user
    .hidden arch_enter_user
arch_enter_user:
    pushq $USER_DS
    pushq %rsi
    pushq $0x202
    pushq $USER_CS
    pushq %rdi
    xorl %eax, %eax
    xorl %ebx, %ebx
    xorl %ecx, %ecx
    xorl %edx, %edx
    xorl %esi, %esi
    xorl %edi, %edi
    xorl %ebp, %ebp
    xorl %r8d, %r8d
    xorl %r9d, %r9d
    xorl %r10d, %r10d
    xorl %r11d, %r11d
    xorl %r12d, %r12d
    xorl %r13d, %r13d
    xorl %r14d, %r14d
    xorl %r15d, %r15d
    iretq

    .macro trap name, vector, cpu_error=0
    .global \name
    .hidden \name
\name:
    .if !\cpu_error
    pushq $0
    .endif
    pushq $\vector
    jmp dispatch
    .endm

    trap fault_ud, 6
    trap fault_df, 8, 1
    trap fault_gp, 13, 1
    trap fault_pf, 14, 1
    trap irq_timer, TIMER_VECTOR
    trap irq_syscall, USER_SYSCALL_VECTOR
    trap irq_default, 254
    trap irq_spurious, APIC_SPURIOUS_VECTOR

dispatch:
    cld
    pushq %rax
    pushq %rbx
    pushq %rcx
    pushq %rdx
    pushq %rdi
    pushq %rsi
    pushq %rbp
    pushq %r8
    pushq %r9
    pushq %r10
    pushq %r11
    pushq %r12
    pushq %r13
    pushq %r14
    pushq %r15
    movq %rsp, %rbx
    movq %rbx, %rdi
    andq $-16, %rsp
    call arch_dispatch
    movq %rbx, %rsp
    popq %r15
    popq %r14
    popq %r13
    popq %r12
    popq %r11
    popq %r10
    popq %r9
    popq %r8
    popq %rbp
    popq %rsi
    popq %rdi
    popq %rdx
    popq %rcx
    popq %rbx
    popq %rax
    addq $16, %rsp
    iretq

    .section .note.GNU-stack,"",@progbits
