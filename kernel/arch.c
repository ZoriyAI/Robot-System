#include "arch.h"
#include "block.h"
#include "memory.h"
#include "user_abi.h"

struct __attribute__((packed)) table_pointer {
    uint16_t limit;
    uintptr_t base;
};

struct __attribute__((packed)) task_state {
    uint32_t reserved;
    uint64_t rsp[3];
    uint64_t reserved2;
    uint64_t ist[7];
    uint64_t reserved3;
    uint16_t reserved4;
    uint16_t iomap;
};

struct __attribute__((packed)) interrupt_gate {
    uint16_t offset_low, selector;
    uint8_t ist, flags;
    uint16_t offset_middle;
    uint32_t offset_high, reserved;
};

struct trap_frame {
    uint64_t r15, r14, r13, r12, r11, r10, r9, r8;
    uint64_t rbp, rsi, rdi, rdx, rcx, rbx, rax;
    uint64_t vector, error, rip, cs, rflags, rsp, ss;
};

_Static_assert(sizeof(struct task_state) == 104 && offsetof(struct task_state, rsp) == 4, "TSS ABI");
_Static_assert(sizeof(struct interrupt_gate) == 16, "IDT ABI");
_Static_assert(offsetof(struct trap_frame, vector) == 120, "interrupt frame ABI");
_Static_assert(offsetof(struct trap_frame, rip) == 136, "interrupt return frame ABI");
_Static_assert(offsetof(struct trap_frame, ss) == 168, "interrupt stack selector ABI");

extern void arch_load_gdt(const struct table_pointer *, uint16_t);
extern KERNEL_ASM_SYMBOL void irq_default(void), irq_timer(void), irq_syscall(void), irq_spurious(void);
extern KERNEL_ASM_SYMBOL void fault_ud(void), fault_df(void), fault_gp(void), fault_pf(void);

static uint64_t gdt[] = {
    0, UINT64_C(0x00af9a000000ffff), UINT64_C(0x00cf92000000ffff),
    UINT64_C(0x00cff2000000ffff), UINT64_C(0x00affa000000ffff), 0, 0
};
static struct task_state tss;
static struct interrupt_gate idt[256];
static volatile uint32_t *apic;
static int x2apic;
static volatile uint64_t ticks;
static int saw_user;
static int console_restarted;

static uint64_t read_msr(uint32_t reg)
{
    uint32_t low, high;
    __asm__ volatile("rdmsr" : "=a"(low), "=d"(high) : "c"(reg));
    return ((uint64_t)high << 32) | low;
}

static void apic_write(unsigned reg, uint32_t value)
{
    if (x2apic) {
        __asm__ volatile("wrmsr" : : "a"(value), "d"(0), "c"(0x800 + (reg >> 4)) : "memory");
    } else {
        apic[reg / sizeof(*apic)] = value;
    }
}

static uint32_t apic_read(unsigned reg)
{
    return x2apic ? (uint32_t)read_msr(0x800 + (reg >> 4)) : apic[reg / sizeof(*apic)];
}

static void set_gate(unsigned vector, void (*entry)(void), uint8_t flags)
{
    uintptr_t offset = (uintptr_t)entry;
    idt[vector] = (struct interrupt_gate){
        .offset_low = offset,
        .selector = KERNEL_CS,
        .flags = flags,
        .offset_middle = offset >> 16,
        .offset_high = offset >> 32,
    };
}

void arch_prepare(void)
{
    uintptr_t base = (uintptr_t)&tss;
    uint64_t limit = sizeof(tss) - 1;
    tss.rsp[0] = (uintptr_t)kernel_stack_top;
    tss.iomap = sizeof(tss);
    gdt[5] = limit | ((base & UINT64_C(0xffffff)) << 16) | UINT64_C(0x890000000000)
        | ((base & UINT64_C(0xff000000)) << 32);
    gdt[6] = base >> 32;
    const struct table_pointer gdt_pointer = {sizeof(gdt) - 1, (uintptr_t)gdt};
    arch_load_gdt(&gdt_pointer, TSS_SELECTOR);

    for (unsigned i = 0; i < 256; ++i) {
        set_gate(i, irq_default, 0x8e);
    }
    set_gate(6, fault_ud, 0x8e);
    set_gate(8, fault_df, 0x8e);
    set_gate(13, fault_gp, 0x8e);
    set_gate(14, fault_pf, 0x8e);
    set_gate(TIMER_VECTOR, irq_timer, 0x8e);
    set_gate(USER_SYSCALL_VECTOR, irq_syscall, 0xee);
    set_gate(APIC_SPURIOUS_VECTOR, irq_spurious, 0x8e);
    const struct table_pointer idt_pointer = {sizeof(idt) - 1, (uintptr_t)idt};
    __asm__ volatile("lidt %0" : : "m"(idt_pointer) : "memory");
}

void arch_start_timer(void)
{
    uint64_t base = read_msr(0x1b);
    if ((base & (1u << 11)) == 0) {
        boot_error("local_apic_unavailable");
    }
    x2apic = (base & (1u << 10)) != 0;
    apic = (void *)(uintptr_t)(base & UINT64_C(0xffffff000));
    // Mask the legacy PIC and local sources left by firmware before enabling the timer.
    __asm__ volatile("outb %%al, $0x21; outb %%al, $0xa1" : : "a"(0xff));
    apic_write(0x80, 0);
    apic_write(0xf0, (1u << 8) | APIC_SPURIOUS_VECTOR);
    apic_write(0x350, 1u << 16);
    apic_write(0x360, 1u << 16);
    apic_write(0x370, (1u << 16) | 0xfe);
    if (((apic_read(0x30) >> 16) & 0xff) >= 4) {
        apic_write(0x340, 1u << 16);
    }
    apic_write(0x3e0, 0x03);
    apic_write(0x320, (1u << 17) | TIMER_VECTOR);
    apic_write(0x380, 2000000);
}

uint64_t arch_timer_ticks(void)
{
    return ticks;
}

static void restart_console(struct trap_frame *frame)
{
    if (console_restarted) {
        uart_write("ROBOT_USER_FAULT_LIMIT vector=6\n");
        kernel_halt();
    }
    console_restarted = 1;
    saw_user = 0;
    memory_reset_user_stack();
    // Return through iretq with the same selectors, flags, and stack as the initial console.
    *frame = (struct trap_frame){
        .rip = USER_CODE_BASE, .cs = USER_CS, .rflags = 0x202,
        .rsp = USER_STACK_TOP - 8, .ss = USER_DS,
    };
    uart_write("ROBOT_USER_CONSOLE_RESTART vector=6\n");
}

void arch_dispatch(struct trap_frame *frame)
{
    if (frame->vector == TIMER_VECTOR) {
        ++ticks;
        apic_write(0xb0, 0);
        return;
    }
    if (frame->vector == APIC_SPURIOUS_VECTOR) {
        return;
    }
    if (frame->vector == 6 && frame->cs == USER_CS) {
        restart_console(frame);
        return;
    }
    if (frame->vector != USER_SYSCALL_VECTOR || (frame->cs & 3) != 3) {
        uart_write("ROBOT_KERNEL_FAULT vector=");
        uart_write_decimal(frame->vector);
        uart_write(" error=");
        uart_write_decimal(frame->error);
        uart_write("\n");
        kernel_halt();
    }
    if (!saw_user) {
        saw_user = 1;
        uart_write("ROBOT_USER_SYSCALL cpl=3\n");
    }
    switch (frame->rax) {
    case USER_SYS_READ: {
        int ch;
        while ((ch = uart_read_char()) < 0) {
            __asm__ volatile("sti; hlt; cli" ::: "memory");
        }
        frame->rax = (uint64_t)ch;
        break;
    }
    case USER_SYS_WRITE:
        frame->rax = memory_console_write(frame->rdi, frame->rsi);
        break;
    case USER_SYS_TICKS:
        frame->rax = ticks;
        break;
    case USER_SYS_BLOCK_READ:
    case USER_SYS_BLOCK_WRITE:
        frame->rax = block_user_transfer(frame->rdi, frame->rsi, frame->rax == USER_SYS_BLOCK_WRITE);
        break;
    case USER_SYS_BLOCK_READ_PAIR:
        frame->rax = block_user_read_pair(frame->rdi, frame->rsi);
        break;
    case USER_SYS_BLOCK_FLUSH:
        frame->rax = block_flush();
        break;
    case USER_SYS_BLOCK_CAPACITY:
        frame->rax = block_capacity();
        break;
    case USER_SYS_EXIT:
        uart_write("ROBOT_USER_EXIT status=");
        uart_write_decimal(frame->rdi);
        uart_write("\n");
        kernel_halt();
    default:
        frame->rax = UINT64_MAX;
    }
}
