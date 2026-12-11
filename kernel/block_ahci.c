#include "arch.h"
#include "block_ahci.h"
#include "memory.h"
#include "pci.h"
#include "user_abi.h"

enum {
    ghc = 0x04, ports = 0x0c, cap2 = 0x24, ownership = 0x28,
    port0 = 0x100, clb = port0, clbu = port0 + 4, fb = port0 + 8, fbu = port0 + 12,
    pis = port0 + 0x10, pie = port0 + 0x14, cmd = port0 + 0x18,
    tfd = port0 + 0x20, sig = port0 + 0x24, ssts = port0 + 0x28,
    sctl = port0 + 0x2c, serr = port0 + 0x30, sact = port0 + 0x34, ci = port0 + 0x38,
    dma_running = 1 << 15, fis_running = 1 << 14, fis_enable = 1 << 4, start = 1,
    data_ready = 1 << 3, busy = 1 << 7, task_error = 1 | (1 << 5),
    port_errors = 0x7d800000, command_slot = 1, sata_signature = 0x101,
    ident = 0xec, read_ext = 0x25, write_ext = 0x35, flush_ext = 0xea, sector_bytes = 512,
};
#define AHCI_ENABLE (UINT32_C(1) << 31)

struct command_header {
    uint32_t flags, transferred, table, table_upper, reserved[4];
};

struct region {
    uint32_t address, address_upper, reserved, extent;
};

struct command_table {
    uint8_t fis[64], atapi[16], reserved[48];
    struct region prd;
};

_Static_assert(sizeof(struct command_header) == 32, "AHCI command header");
_Static_assert(offsetof(struct command_table, prd) == 0x80, "AHCI PRDT layout");

static volatile uint32_t *registers;
static volatile struct command_header *header;
static struct command_table *table;
static unsigned char *data;
static int device_failed, journal_validated;

static uint32_t read_register(unsigned offset)
{
    return registers[offset / sizeof(uint32_t)];
}

static void write_register(unsigned offset, uint32_t value)
{
    registers[offset / sizeof(uint32_t)] = value;
}

static int wait_match(unsigned offset, uint32_t mask, uint32_t expected)
{
    for (unsigned trial = 0; trial < 1024; ++trial) {
        if ((read_register(offset) & mask) == expected) {
            return 0;
        }
        __asm__ volatile("pause");
    }
    const uint64_t before = arch_timer_ticks();
    __asm__ volatile("sti" ::: "memory");
    while ((read_register(offset) & mask) != expected && arch_timer_ticks() - before < 128) {
        __asm__ volatile("pause");
    }
    __asm__ volatile("cli" ::: "memory");
    return (read_register(offset) & mask) == expected ? 0 : -1;
}

static int wait_clear(unsigned offset, uint32_t mask)
{
    return wait_match(offset, mask, 0);
}

static int unavailable(const char *reason, uint32_t detail)
{
    uart_write("ROBOT_AHCI_UNAVAILABLE ");
    uart_write(reason);
    uart_write(" detail=");
    uart_write_decimal(detail);
    uart_write("\n");
    return -1;
}

static int use_port(void)
{
    if ((read_register(cap2) & 1) && (read_register(ownership) & 1)) {
        return unavailable("firmware-ownership", read_register(ownership));
    }
    write_register(ghc, AHCI_ENABLE);
    if (!(read_register(ports) & 1) || (read_register(ssts) & 0xf0f) != 0x103) {
        return unavailable("port-link", read_register(ssts));
    }
    write_register(pie, 0);
    write_register(cmd, read_register(cmd) & ~start);
    if (wait_clear(cmd, dma_running)) {
        return -1;
    }
    write_register(cmd, read_register(cmd) & ~fis_enable);
    if (wait_clear(cmd, fis_running) || read_register(ci) || read_register(sact)) {
        return -1;
    }

    header = memory_allocate_pages(1);
    void *receive = memory_allocate_pages(1);
    table = memory_allocate_pages(1);
    data = memory_allocate_pages(1);
    write_register(clb, (uintptr_t)header);
    write_register(clbu, 0);
    write_register(fb, (uintptr_t)receive);
    write_register(fbu, 0);
    write_register(pis, UINT32_MAX);
    write_register(serr, UINT32_MAX);
    write_register(cmd, read_register(cmd) | fis_enable);
    if (read_register(sig) != sata_signature) {
        const uint32_t initial_control = read_register(sctl) & ~UINT32_C(15);
        write_register(sctl, initial_control | 1); // COMRESET to receive the register signature.
        const uint64_t before = arch_timer_ticks();
        while (arch_timer_ticks() == before) {
            __asm__ volatile("sti; hlt; cli" ::: "memory");
        }
        write_register(sctl, initial_control);
        if (wait_match(ssts, 0xf0f, 0x103) || wait_match(sig, UINT32_MAX, sata_signature)) {
            return unavailable("port-signature", read_register(sig));
        }
    }
    write_register(pis, UINT32_MAX);
    write_register(serr, UINT32_MAX);
    write_register(cmd, read_register(cmd) | start);
    return 0;
}

static int issue(unsigned opcode, uint64_t sector, size_t count, int write)
{
    if (device_failed || wait_clear(tfd, busy | data_ready)) {
        device_failed = 1;
        return -1;
    }
    if (read_register(ci) || read_register(sact)) {
        device_failed = 1;
        return -1;
    }
    for (unsigned i = 0; i < sizeof(table->fis); ++i) {
        table->fis[i] = 0;
    }
    table->fis[0] = 0x27; // Register host-to-device FIS.
    table->fis[1] = 0x80;
    table->fis[2] = opcode;
    if (opcode == read_ext || opcode == write_ext) {
        table->fis[4] = sector;
        table->fis[5] = sector >> 8;
        table->fis[6] = sector >> 16;
        table->fis[7] = 0x40; // LBA addressing.
        table->fis[8] = sector >> 24;
        table->fis[9] = sector >> 32;
        table->fis[10] = sector >> 40;
        table->fis[12] = count / sector_bytes;
    }
    if (count) {
        table->prd = (struct region){(uintptr_t)data, 0, 0, count - 1};
    }
    header->flags = 5 | (count ? 1 << 16 : 0) | (write ? 1 << 6 : 0);
    header->transferred = 0;
    header->table = (uintptr_t)table;
    header->table_upper = 0;
    write_register(pis, UINT32_MAX);
    write_register(serr, UINT32_MAX);
    __atomic_thread_fence(__ATOMIC_SEQ_CST);
    write_register(ci, command_slot);
    if (wait_clear(ci, command_slot) || (read_register(pis) & port_errors) || (read_register(tfd) & task_error)) {
        uart_write("ROBOT_AHCI_COMMAND_FAILED\n");
        device_failed = 1;
        return -1;
    }
    __atomic_thread_fence(__ATOMIC_SEQ_CST);
    if (header->transferred != count) {
        uart_write("ROBOT_AHCI_TRANSFER_INCOMPLETE\n");
        device_failed = 1;
        return -1;
    }
    return 0;
}

static uint16_t identify_word(unsigned offset)
{
    return data[offset * 2] | ((uint16_t)data[offset * 2 + 1] << 8);
}

static int check_identity(void)
{
    static const char expected[] = "ROBOTX_STATE        ";
    if (issue(ident, 0, sector_bytes, 0)) {
        return -1;
    }
    for (unsigned i = 0; i < sizeof(expected) - 1; ++i) {
        if (data[20 + (i ^ 1)] != (unsigned char)expected[i]) {
            return unavailable("state-disk-tag", i);
        }
    }
    uint16_t features = identify_word(83);
    uint16_t sector = identify_word(106);
    if ((features & 0x6400) != 0x6400
        || ((sector & 0xd000) == 0x5000 && (identify_word(117) != 256 || identify_word(118) != 0))) {
        return unavailable("identify-features", features);
    }
    uint64_t sectors = identify_word(100) | ((uint64_t)identify_word(101) << 16)
        | ((uint64_t)identify_word(102) << 32) | ((uint64_t)identify_word(103) << 48);
    if (sectors != ROBOT_JOURNAL_MIRRORED_SECTORS) {
        return unavailable("state-disk-capacity", (uint32_t)sectors);
    }
    if (issue(read_ext, 0, sector_bytes, 0)) {
        return -1;
    }
    static const char magic[] = "RBTLOG02";
    for (unsigned i = 0; i < sector_bytes; ++i) {
        if (data[i] != (i < sizeof(magic) - 1 ? (unsigned char)magic[i] : 0)) {
            return unavailable("state-disk-format", i);
        }
    }
    return 0;
}

int ahci_journal_open(void)
{
    uint32_t a, b, c, d;
    __asm__ volatile("cpuid" : "=a"(a), "=b"(b), "=c"(c), "=d"(d) : "a"(1), "c"(0));
    if (!(c & (UINT32_C(1) << 31))) {
        return unavailable("virtual-machine-required", 0);
    }
    for (unsigned slot = 0; slot < 32; ++slot) {
        for (unsigned function = 0; function < 8; ++function) {
            if (pci_read_bus0(slot, function, 0) != UINT32_C(0x29228086)) {
                continue;
            }
            uint32_t bar = pci_read_bus0(slot, function, 0x24);
            if (bar < 0x10000000 || (bar & 0xfff) || bar >= 0xff000000) {
                return unavailable("bar", bar);
            }
            memory_mark_mmio(bar);
            registers = (void *)(uintptr_t)bar;
            pci_enable_bus0(slot, function, 6);
            if (use_port() || check_identity()) {
                return -1;
            }
            journal_validated = 1;
            return 0;
        }
    }
    return unavailable("controller-not-found", 0);
}

int ahci_journal_transfer(uint64_t sector, unsigned char *buffer, size_t count, int write)
{
    if (!journal_validated || (count != sector_bytes && count != 2 * sector_bytes)
        || sector >= ROBOT_JOURNAL_MIRRORED_SECTORS
        || count / sector_bytes > ROBOT_JOURNAL_MIRRORED_SECTORS - sector
        || (write && (sector == 0 || count != sector_bytes))) {
        return -1;
    }
    if (write) {
        for (size_t i = 0; i < count; ++i) {
            data[i] = buffer[i];
        }
    }
    if (issue(write ? write_ext : read_ext, sector, count, write)) {
        return -1;
    }
    if (!write) {
        for (size_t i = 0; i < count; ++i) {
            buffer[i] = data[i];
        }
    }
    return 0;
}

int ahci_journal_flush(void)
{
    return journal_validated ? issue(flush_ext, 0, 0, 0) : -1;
}
