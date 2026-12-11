#include "arch.h"
#include "block.h"
#include "memory.h"
#include "user_abi.h"

_Noreturn void kernel_halt(void)
{
    for (;;) {
        __asm__ volatile("cli; hlt" ::: "memory");
    }
}

_Noreturn void boot_error(const char *reason)
{
    uart_write("ROBOT_BOOT_ERROR ");
    uart_write(reason);
    uart_write("\n");
    kernel_halt();
}

_Noreturn void kernel_main(const struct boot_info *info)
{
    uintptr_t stack;
    uintptr_t flags;
    __asm__ volatile("mov %%rsp, %0; pushfq; pop %1" : "=r"(stack), "=r"(flags) : : "memory");
    if (stack < (uintptr_t)kernel_stack_bottom || stack >= (uintptr_t)kernel_stack_top
        || (flags & UINT64_C(0x200)) != 0) {
        boot_error("kernel_handoff");
    }
    uart_write("ROBOT_KERNEL_STACK_OK\n");

    if (info == NULL || info->memory_map == NULL || info->descriptor_version != 1
        || info->memory_map_size == 0 || info->descriptor_size < sizeof(struct memory_descriptor)
        || info->memory_map_size % info->descriptor_size != 0) {
        boot_error("invalid_memory_map");
    }
    uint64_t conventional_pages = 0;
    for (size_t offset = 0; offset < info->memory_map_size; offset += info->descriptor_size) {
        struct memory_descriptor descriptor = memory_descriptor_at(info, offset);
        if (descriptor.type == 7) {
            if (descriptor.pages > UINT64_MAX - conventional_pages) {
                boot_error("invalid_page_count");
            }
            conventional_pages += descriptor.pages;
        }
    }
    if (conventional_pages == 0) {
        boot_error("no_conventional_memory");
    }
    uart_write("ROBOT_KERNEL_MEMORY descriptors=");
    uart_write_decimal(info->memory_map_size / info->descriptor_size);
    uart_write(" conventional_pages=");
    uart_write_decimal(conventional_pages);
    uart_write("\n");
    arch_prepare();
    memory_start_user(info);
#ifdef ROBOT_QEMU_AHCI
    arch_start_timer();
    block_init();
#else
    block_init();
    arch_start_timer();
#endif
    uart_write("ROBOT_KERNEL_BOOT_OK build=" ROBOT_BUILD_ID "\n");
    arch_enter_user(USER_CODE_BASE, USER_STACK_TOP - 8);
}
