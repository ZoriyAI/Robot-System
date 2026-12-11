#ifndef ROBOT_BLOCK_H
#define ROBOT_BLOCK_H

#include "boot.h"

void block_init(void);
uint64_t block_capacity(void);
uint64_t block_user_transfer(uint64_t sector, uint64_t user_buffer, int write);
uint64_t block_user_read_pair(uint64_t sector, uint64_t user_buffer);
uint64_t block_flush(void);

#endif
