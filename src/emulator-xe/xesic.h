#ifndef XESIC_H
#define XESIC_H
#include <stdint.h>
#include <stdio.h>
#define XESIC_MEMORY 0x100000u
#define XESIC_RETURN 0xFFFFFFu
typedef struct {
    uint8_t memory[XESIC_MEMORY];
    uint32_t a, x, l, b, s, t, pc;
    uint64_t f;
    int cc;
    unsigned long steps;
} XeMachine;
int xesic_load(FILE *in, XeMachine *m);
typedef void (*XeObserver)(const XeMachine *before, const XeMachine *after, void *ctx);
int xesic_run_observed(XeMachine *m, unsigned long limit, XeObserver obs, void *ctx);
int xesic_run(XeMachine *m, unsigned long limit);
#endif
