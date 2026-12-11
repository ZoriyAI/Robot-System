#ifndef ROBOT_ARCH_H
#define ROBOT_ARCH_H

#define KERNEL_CS 0x08
#define KERNEL_DS 0x10
#define USER_DS 0x1b
#define USER_CS 0x23
#define TSS_SELECTOR 0x28
#define TIMER_VECTOR 32
#define APIC_SPURIOUS_VECTOR 255

#ifndef __ASSEMBLER__
#include "boot.h"
void arch_prepare(void);
void arch_start_timer(void);
uint64_t arch_timer_ticks(void);
_Noreturn void arch_enter_user(uintptr_t entry, uintptr_t stack);
#endif

#endif
