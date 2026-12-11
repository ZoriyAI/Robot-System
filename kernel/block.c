#include "arch.h"
#include "block.h"
#include "memory.h"
#include "pci.h"
#ifdef ROBOT_QEMU_AHCI
#include "block_ahci.h"
#include "user_abi.h"
#endif

enum {
    status_ack = 1, status_driver = 2, status_driver_ok = 4, status_failed = 128,
    readonly = 1 << 5, flush_feature = 1 << 9, desc_next = 1, desc_write = 2,
    disk_read = 0, disk_write = 1, disk_flush = 4, sector_size = 512,
};

struct descriptor {
    uint64_t address;
    uint32_t length;
    uint16_t flags, next;
};
struct used_entry { uint32_t id, length; };
struct request { uint32_t operation, priority; uint64_t sector; };

static uint16_t base, queue_size, submitted;
static uint64_t capacity;
static volatile struct descriptor *descriptors;
static volatile uint16_t *available, *used_index;
static volatile struct used_entry *used;
static struct request header;
static unsigned char bounce[2 * sector_size];
static volatile uint8_t response;
static int online;
#ifdef ROBOT_QEMU_AHCI
static int sata;
#endif

static void out8(uint16_t port, uint8_t value)
{
    __asm__ volatile("outb %0,%1" : : "a"(value), "Nd"(port));
}

static void out16(uint16_t port, uint16_t value)
{
    __asm__ volatile("outw %0,%1" : : "a"(value), "Nd"(port));
}

static void out32(uint16_t port, uint32_t value)
{
    __asm__ volatile("outl %0,%1" : : "a"(value), "Nd"(port));
}

static uint8_t in8(uint16_t port)
{
    uint8_t value;
    __asm__ volatile("inb %1,%0" : "=a"(value) : "Nd"(port));
    return value;
}

static uint16_t in16(uint16_t port)
{
    uint16_t value;
    __asm__ volatile("inw %1,%0" : "=a"(value) : "Nd"(port));
    return value;
}

static uint32_t in32(uint16_t port)
{
    uint32_t value;
    __asm__ volatile("inl %1,%0" : "=a"(value) : "Nd"(port));
    return value;
}

static int prepare_queue(void)
{
    out8(base + 18, 0);
    out8(base + 18, status_ack | status_driver);
    uint32_t features = in32(base);
    if ((features & readonly) != 0 || (features & flush_feature) == 0) {
        return -1;
    }
    out32(base + 4, flush_feature);
    out16(base + 14, 0);
    queue_size = in16(base + 12);
    if (queue_size < 3 || queue_size > 256 || (queue_size & (queue_size - 1)) != 0) {
        return -1;
    }
    size_t avail_offset = 16 * queue_size;
    size_t used_offset = (avail_offset + 6 + 2 * queue_size + 4095) & ~(size_t)4095;
    size_t bytes = used_offset + 6 + 8 * queue_size;
    unsigned char *queue = memory_allocate_pages((bytes + 4095) / 4096);
    descriptors = (void *)queue;
    available = (void *)(queue + avail_offset);
    used_index = (void *)(queue + used_offset + 2);
    used = (void *)(queue + used_offset + 4);
    available[0] = 1; // Poll completions and suppress queue interrupts.
    capacity = (uint64_t)in32(base + 20) | ((uint64_t)in32(base + 24) << 32);
    if (capacity == 0) {
        return -1;
    }
    out32(base + 8, (uintptr_t)queue >> 12);
    out8(base + 18, status_ack | status_driver | status_driver_ok);
    return 0;
}

void block_init(void)
{
    for (unsigned slot = 0; slot < 32; ++slot) {
        for (unsigned function = 0; function < 8; ++function) {
            if (pci_read_bus0(slot, function, 0) != UINT32_C(0x10011af4)) {
                continue;
            }
            uint32_t bar = pci_read_bus0(slot, function, 0x10);
            if (bar < 4 || bar >= 0xffe0 || (bar & 1) == 0) {
                continue;
            }
            base = bar & 0xfffc;
            pci_enable_bus0(slot, function, 5);
            if (prepare_queue() == 0) {
                online = 1;
                uart_write("ROBOT_STATE_DISK_READY\n");
                return;
            }
            out8(base + 18, status_failed);
        }
    }
#ifdef ROBOT_QEMU_AHCI
    if (ahci_journal_open() == 0) {
        sata = 1;
        online = 1;
        capacity = ROBOT_JOURNAL_MIRRORED_SECTORS;
        uart_write("ROBOT_STATE_DISK_TRANSPORT ahci\n");
        uart_write("ROBOT_STATE_DISK_READY\n");
        return;
    }
#endif
    uart_write("ROBOT_STATE_DISK_UNAVAILABLE\n");
}

static int wait_for_used_entry(void)
{
    // Keep the common case fast. The slower path runs with the APIC timer enabled.
    for (unsigned i = 0; i < 1024; ++i) {
        if (*used_index == submitted) {
            return 0;
        }
        __asm__ volatile("pause");
    }

    // A spin-count timeout changes with the CPU and can expire during normal
    // host writeback. Use a bounded number of delivered guest timer ticks.
    const uint64_t start = arch_timer_ticks();
    __asm__ volatile("sti" ::: "memory");
    while (*used_index != submitted && arch_timer_ticks() - start < 128) {
        __asm__ volatile("pause");
    }
    __asm__ volatile("cli" ::: "memory");
    return *used_index == submitted ? 0 : -1;
}

static int transfer(unsigned operation, uint64_t sector, uint32_t bytes)
{
    if (!online || sector >= capacity || bytes / sector_size > capacity - sector) {
        return -1;
    }
#ifdef ROBOT_QEMU_AHCI
    if (sata) {
        int status = operation == disk_flush ? ahci_journal_flush()
            : ahci_journal_transfer(sector, bounce, bytes, operation == disk_write);
        online = status == 0;
        return status;
    }
#endif
    header = (struct request){operation, 0, sector};
    response = 0xff;
    unsigned status_slot = operation == disk_flush ? 1 : 2;
    descriptors[0] = (struct descriptor){(uintptr_t)&header, sizeof(header), desc_next, 1};
    if (status_slot == 2) {
        descriptors[1] = (struct descriptor){
            (uintptr_t)bounce, bytes, desc_next | (operation == disk_read ? desc_write : 0), 2
        };
    }
    descriptors[status_slot] = (struct descriptor){(uintptr_t)&response, 1, desc_write, 0};
    available[2 + submitted % queue_size] = 0;
    __atomic_thread_fence(__ATOMIC_SEQ_CST);
    uint16_t previous = submitted++;
    available[1] = submitted;
    __atomic_thread_fence(__ATOMIC_SEQ_CST);
    out16(base + 16, 0);
    if (wait_for_used_entry() == 0) {
        __atomic_thread_fence(__ATOMIC_SEQ_CST);
        (void)in8(base + 19);
        uint32_t expected_bytes = operation == disk_read ? bytes + 1 : 1;
        return used[previous % queue_size].id == 0
            && used[previous % queue_size].length == expected_bytes && response == 0 ? 0 : -1;
    }
    uart_write("ROBOT_BLOCK_TIMEOUT operation=");
    uart_write_decimal(operation);
    uart_write(" sector=");
    uart_write_decimal(sector);
    uart_write("\n");
    online = 0;
    out8(base + 18, status_failed);
    return -1;
}

uint64_t block_user_transfer(uint64_t sector, uint64_t buffer, int write)
{
    if (write) {
        if (memory_copy_stack(buffer, bounce, sector_size, 0) != 0) {
            return UINT64_MAX;
        }
    } else if (!memory_user_stack_contains(buffer, sector_size)) {
        return UINT64_MAX;
    }
    if (transfer(write ? disk_write : disk_read, sector, sector_size) != 0) {
        return UINT64_MAX;
    }
    if (!write && memory_copy_stack(buffer, bounce, sector_size, 1) != 0) {
        return UINT64_MAX;
    }
    return 0;
}

uint64_t block_user_read_pair(uint64_t sector, uint64_t buffer)
{
    if (!memory_user_stack_contains(buffer, sizeof(bounce))
        || transfer(disk_read, sector, sizeof(bounce)) != 0
        || memory_copy_stack(buffer, bounce, sizeof(bounce), 1) != 0) {
        return UINT64_MAX;
    }
    return 0;
}

uint64_t block_flush(void)
{
    return transfer(disk_flush, 0, 0) == 0 ? 0 : UINT64_MAX;
}

uint64_t block_capacity(void)
{
    return online ? capacity : 0;
}
