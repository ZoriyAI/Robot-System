#include "boot.h"

enum { com1 = 0x3f8 };

static void out_byte(uint16_t port, uint8_t value)
{
    __asm__ volatile("outb %0, %1" : : "a"(value), "Nd"(port));
}

static uint8_t in_byte(uint16_t port)
{
    uint8_t value;
    __asm__ volatile("inb %1, %0" : "=a"(value) : "Nd"(port));
    return value;
}

void uart_init(void)
{
    out_byte(com1 + 3, 0x03);
    out_byte(com1 + 1, 0);
    out_byte(com1 + 3, 0x80);
    out_byte(com1, 1);
    out_byte(com1 + 1, 0);
    out_byte(com1 + 3, 0x03);
    out_byte(com1 + 2, 0x07);
    out_byte(com1 + 4, 0x03);
}

static void uart_byte(uint8_t value)
{
    for (unsigned wait = 0; wait < 100000; ++wait) {
        if ((in_byte(com1 + 5) & 0x20) != 0) {
            out_byte(com1, value);
            return;
        }
        __asm__ volatile("pause");
    }
}

void uart_put_char(uint8_t value)
{
    if (value == '\n') {
        uart_byte('\r');
    }
    uart_byte(value);
}

int uart_read_char(void)
{
    return (in_byte(com1 + 5) & 1) != 0 ? in_byte(com1) : -1;
}

void uart_write(const char *text)
{
    for (; *text != '\0'; ++text) {
        uart_put_char((uint8_t)*text);
    }
}

void uart_write_decimal(uint64_t value)
{
    char buffer[21];
    char *digit = buffer + sizeof(buffer) - 1;
    *digit = '\0';
    do {
        *--digit = (char)('0' + value % 10);
        value /= 10;
    } while (value != 0);
    uart_write(digit);
}
