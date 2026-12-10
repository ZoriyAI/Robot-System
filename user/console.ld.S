#include "user_abi.h"

ENTRY(console_main)
SECTIONS
{
    . = USER_CODE_BASE;
    .text : { KEEP(*(.text.start)) *(.text*) *(.rodata*) }
    .unexpected : { *(.data*) *(.bss*) *(.got*) }
    /DISCARD/ : { *(.comment) *(.note*) *(.eh_frame*) }
}
ASSERT(console_main == USER_CODE_BASE, "console entry must start its image")
ASSERT(SIZEOF(.unexpected) == 0, "console requires writable image segments")
