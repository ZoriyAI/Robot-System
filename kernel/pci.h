#ifndef ROBOT_PCI_H
#define ROBOT_PCI_H

#include "boot.h"

static inline void pci_select_bus0(unsigned slot, unsigned function, unsigned reg)
{
    uint32_t address = UINT32_C(0x80000000) | (slot << 11) | (function << 8) | reg;
    __asm__ volatile("outl %0, %w1" : : "a"(address), "Nd"(0xcf8));
}

static inline uint32_t pci_read_bus0(unsigned slot, unsigned function, unsigned reg)
{
    uint32_t value;
    pci_select_bus0(slot, function, reg);
    __asm__ volatile("inl %w1, %0" : "=a"(value) : "Nd"(0xcfc));
    return value;
}

static inline void pci_enable_bus0(unsigned slot, unsigned function, uint16_t mask)
{
    uint16_t command = pci_read_bus0(slot, function, 4);
    pci_select_bus0(slot, function, 4);
    __asm__ volatile("outw %0, %w1" : : "a"((uint16_t)(command | mask)), "Nd"(0xcfc));
}

#endif
