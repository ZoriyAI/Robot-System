    .section .rodata,"a",@progbits
    .global console_image_start, console_image_end
    .hidden console_image_start, console_image_end
console_image_start:
    .incbin "console.bin"
console_image_end:
    .section .note.GNU-stack,"",@progbits
