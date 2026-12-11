#ifndef ROBOT_BLOCK_AHCI_H
#define ROBOT_BLOCK_AHCI_H

#include "boot.h"

int ahci_journal_open(void);
int ahci_journal_transfer(uint64_t sector, unsigned char *bytes, size_t count, int write);
int ahci_journal_flush(void);

#endif
