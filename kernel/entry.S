    .text
    .global boot_enter_kernel
    .hidden boot_enter_kernel
    .type boot_enter_kernel, @function
boot_enter_kernel:
    cli
    cld
    leaq kernel_stack_top(%rip), %rsp
    xorl %ebp, %ebp
    call kernel_main
    ud2
    .size boot_enter_kernel, .-boot_enter_kernel

    .bss
    .balign 16
    .global kernel_stack_bottom
    .hidden kernel_stack_bottom
kernel_stack_bottom:
    .skip 16384
    .global kernel_stack_top
    .hidden kernel_stack_top
kernel_stack_top:

    .section .note.GNU-stack,"",@progbits
