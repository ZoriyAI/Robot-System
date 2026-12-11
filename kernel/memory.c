#include "memory.h"
#include "user_abi.h"

enum { page_size = 4096, huge_page_size = 2097152, table_entries = 512, user_pages = 4 };
enum { present = 1, writable = 2, user = 4, cache_disable = 16, huge = 128 };
#define NX (UINT64_C(1) << 63)
#define IDENTITY_LIMIT (UINT64_C(4) << 30)
#define STACK_BASE (USER_STACK_TOP - user_pages * page_size)

extern KERNEL_ASM_SYMBOL const unsigned char console_image_start[], console_image_end[];

static const struct boot_info *boot_map;
static size_t next_descriptor;
static uint64_t page_next, page_end;
static uint64_t *root;
static unsigned char *text_frames[user_pages], *stack_frames[user_pages];
static size_t text_size;

struct memory_descriptor memory_descriptor_at(const struct boot_info *info, size_t offset)
{
    struct memory_descriptor descriptor;
    for (size_t i = 0; i < sizeof(descriptor); ++i) {
        ((unsigned char *)&descriptor)[i] = info->memory_map[offset + i];
    }
    return descriptor;
}

void *memory_allocate_pages(size_t count)
{
    if (count == 0 || count > 8) {
        boot_error("invalid_frame_count");
    }
    size_t bytes = count * page_size;
    while (page_end - page_next < bytes) {
        if (next_descriptor == boot_map->memory_map_size) {
            boot_error("out_of_conventional_pages");
        }
        struct memory_descriptor range = memory_descriptor_at(boot_map, next_descriptor);
        next_descriptor += boot_map->descriptor_size;
        uint64_t base = range.physical_start;
        if (range.type != 7 || base >= IDENTITY_LIMIT || base % page_size != 0
            || range.pages > (UINT64_MAX - base) / page_size) {
            continue;
        }
        uint64_t end = base + range.pages * page_size;
        if (end > IDENTITY_LIMIT) {
            end = IDENTITY_LIMIT;
        }
        // Leave low firmware and legacy device space out of the allocation pool.
        if (base < 0x100000) {
            base = 0x100000;
        }
        if (base < end) {
            page_next = base;
            page_end = end;
        }
    }
    uint64_t *frame = (void *)(uintptr_t)page_next;
    page_next += bytes;
    for (size_t i = 0; i < bytes / sizeof(*frame); ++i) {
        frame[i] = 0;
    }
    return frame;
}

static void *allocate_page(void)
{
    return memory_allocate_pages(1);
}

static uint64_t *user_child(uint64_t *table, size_t slot)
{
    if ((table[slot] & present) == 0) {
        table[slot] = (uintptr_t)allocate_page() | present | writable | user;
    }
    return (void *)(uintptr_t)(table[slot] & ~UINT64_C(0xfff));
}

static void map_user(uint64_t address, unsigned char *frame, uint64_t flags)
{
    uint64_t *l3 = user_child(root, (address >> 39) & 511);
    uint64_t *l2 = user_child(l3, (address >> 30) & 511);
    uint64_t *l1 = user_child(l2, (address >> 21) & 511);
    l1[(address >> 12) & 511] = (uintptr_t)frame | present | user | flags;
}

static void map_supervisor(uint64_t apic_address)
{
    uint64_t *l3 = allocate_page();
    root[0] = (uintptr_t)l3 | present | writable;
    uint64_t address = 0;
    for (size_t gigabyte = 0; gigabyte < 4; ++gigabyte) {
        uint64_t *l2 = allocate_page();
        l3[gigabyte] = (uintptr_t)l2 | present | writable;
        for (size_t i = 0; i < table_entries; ++i) {
            uint64_t flags = present | writable | huge;
            if (apic_address >= address && apic_address < address + huge_page_size) {
                flags |= cache_disable;
            }
            l2[i] = address | flags;
            address += huge_page_size;
        }
    }
}

void memory_start_user(const struct boot_info *info)
{
    boot_map = info;
    root = allocate_page();
    uint32_t lo, hi;
    __asm__ volatile("rdmsr" : "=a"(lo), "=d"(hi) : "c"(0x1b));
    map_supervisor((((uint64_t)hi << 32) | lo) & UINT64_C(0xffffff000));

    text_size = (uintptr_t)console_image_end - (uintptr_t)console_image_start;
    if (text_size == 0 || text_size > user_pages * page_size) {
        boot_error("invalid_console_image");
    }
    for (size_t offset = 0; offset < text_size; offset += page_size) {
        unsigned char *frame = allocate_page();
        text_frames[offset / page_size] = frame;
        for (size_t i = 0; i < page_size && offset + i < text_size; ++i) {
            frame[i] = console_image_start[offset + i];
        }
        map_user(USER_CODE_BASE + offset, frame, 0);
    }
    for (size_t i = 0; i < user_pages; ++i) {
        stack_frames[i] = allocate_page();
        map_user(STACK_BASE + i * page_size, stack_frames[i], writable | NX);
    }

    uintptr_t cr4;
    __asm__ volatile("mov %%cr4, %0" : "=r"(cr4));
    if ((cr4 & (1u << 12)) != 0) {
        boot_error("requires_four_level_paging");
    }
    // Drop any firmware global TLB entries before installing our own address map.
    cr4 &= ~(uintptr_t)(1u << 7);
    __asm__ volatile("mov %0, %%cr4" : : "r"(cr4) : "memory");
    __asm__ volatile("rdmsr" : "=a"(lo), "=d"(hi) : "c"(0xc0000080u));
    lo |= 1u << 11;
    __asm__ volatile("wrmsr" : : "a"(lo), "d"(hi), "c"(0xc0000080u) : "memory");
    __asm__ volatile("mov %0, %%cr3" : : "r"((uintptr_t)root) : "memory");
    uart_write("ROBOT_USER_MAP_READY\n");
}

#ifdef ROBOT_QEMU_AHCI
void memory_mark_mmio(uint32_t address)
{
    const uint64_t entry_address_mask = UINT64_C(0x000ffffffffff000);
    uint64_t *l3 = (void *)(uintptr_t)(root[0] & entry_address_mask);
    uint64_t *l2 = (void *)(uintptr_t)(l3[address >> 30] & entry_address_mask);
    l2[(address >> 21) & 511] |= cache_disable;
    __asm__ volatile("invlpg (%0)" : : "r"((uintptr_t)address) : "memory");
}
#endif

void memory_reset_user_stack(void)
{
    for (size_t page = 0; page < user_pages; ++page) {
        for (size_t offset = 0; offset < page_size; ++offset) {
            stack_frames[page][offset] = 0;
        }
    }
}

uint64_t memory_console_write(uint64_t address, uint64_t count)
{
    if (count == 0) {
        return 0;
    }
    if (count > 256 || address > UINT64_MAX - count) {
        return UINT64_MAX;
    }
    unsigned char **frames;
    uint64_t offset;
    if (address >= USER_CODE_BASE && address + count <= USER_CODE_BASE + text_size) {
        frames = text_frames;
        offset = address - USER_CODE_BASE;
    } else if (address >= STACK_BASE && address + count <= USER_STACK_TOP) {
        frames = stack_frames;
        offset = address - STACK_BASE;
    } else {
        return UINT64_MAX;
    }
    for (uint64_t i = 0; i < count; ++i, ++offset) {
        // Copy through the supervisor alias. No privileged dereference of a user address.
        uart_put_char(frames[offset / page_size][offset % page_size]);
    }
    return count;
}

int memory_user_stack_contains(uint64_t address, size_t count)
{
    return address >= STACK_BASE && address <= USER_STACK_TOP && count <= USER_STACK_TOP - address;
}

int memory_copy_stack(uint64_t address, void *buffer, size_t count, int to_user)
{
    if (!memory_user_stack_contains(address, count)) {
        return -1;
    }
    size_t offset = address - STACK_BASE;
    unsigned char *bytes = buffer;
    for (size_t i = 0; i < count; ++i, ++offset) {
        unsigned char *user_byte = &stack_frames[offset / page_size][offset % page_size];
        if (to_user) {
            *user_byte = bytes[i];
        } else {
            bytes[i] = *user_byte;
        }
    }
    return 0;
}
