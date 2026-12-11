#ifndef ROBOT_MEMORY_H
#define ROBOT_MEMORY_H

#include "boot.h"

struct memory_descriptor memory_descriptor_at(const struct boot_info *info, size_t offset);
void memory_start_user(const struct boot_info *info);
void memory_reset_user_stack(void);
#ifdef ROBOT_QEMU_AHCI
void memory_mark_mmio(uint32_t address);
#endif
uint64_t memory_console_write(uint64_t address, uint64_t count);
void *memory_allocate_pages(size_t count);
int memory_user_stack_contains(uint64_t address, size_t count);
int memory_copy_stack(uint64_t address, void *buffer, size_t count, int to_user);

#endif
