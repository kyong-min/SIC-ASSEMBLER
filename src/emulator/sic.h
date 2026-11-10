#ifndef SIC_H
#define SIC_H
#include <stdint.h>
#include <stdio.h>
#define SIC_MEMORY 32768
#define SIC_RETURN 0xFFFFFFu
typedef struct {uint8_t memory[SIC_MEMORY]; uint32_t a,x,l,pc; int cc; unsigned long steps;} Machine;
int sic_load(FILE *in,Machine *m);
int sic_run(Machine *m,unsigned long limit);
#endif
