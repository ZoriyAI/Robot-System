#ifndef ROBOT_BOOT_H
#define ROBOT_BOOT_H

#include <stddef.h>
#include <stdint.h>

// The firmware produces this map. The kernel only needs this descriptor prefix.
struct memory_descriptor {
    uint32_t type;
    uint32_t reserved;
    uint64_t physical_start;
    uint64_t virtual_start;
    uint64_t pages;
    uint64_t attributes;
};

struct boot_info {
    const unsigned char *memory_map;
    size_t memory_map_size;
    size_t descriptor_size;
    uint32_t descriptor_version;
};

_Static_assert(sizeof(struct memory_descriptor) == 40, "unexpected UEFI descriptor layout");

#define KERNEL_ASM_SYMBOL __attribute__((visibility("hidden")))
extern KERNEL_ASM_SYMBOL unsigned char kernel_stack_bottom[], kernel_stack_top[];

void uart_init(void);
void uart_put_char(uint8_t value);
int uart_read_char(void);
void uart_write(const char *text);
void uart_write_decimal(uint64_t value);
_Noreturn void kernel_halt(void);
_Noreturn void boot_error(const char *reason);
_Noreturn void boot_enter_kernel(const struct boot_info *info);
_Noreturn void kernel_main(const struct boot_info *info);

#endif
