#include "xesic.h"
#include <string.h>
#include <ctype.h>

static int hexval(const char *s, size_t n, unsigned *v) {
    size_t i; *v = 0;
    if (strlen(s) != n) return 0;
    for (i = 0; i < n; ++i) {
        unsigned c = (unsigned char)s[i], d;
        if (c >= '0' && c <= '9') d = c - '0';
        else if (c >= 'A' && c <= 'F') d = c - 'A' + 10;
        else if (c >= 'a' && c <= 'f') d = c - 'a' + 10;
        else return 0;
        *v = *v * 16 + d;
    }
    return 1;
}

/*
 * NOTE: loader does not apply M-record relocations because the program
 * is loaded at the absolute address recorded in the H record. M records are
 * validated for format and range only. When the load base equals the H-record
 * start address, all format-4 address fields are already correct as assembled.
 */
int xesic_load(FILE *in, XeMachine *m) {
    char line[512];
    unsigned start = 0, length = 0, entry = 0;
    int state = 0;
    unsigned char loaded[XESIC_MEMORY];

    memset(m, 0, sizeof(*m));
    memset(loaded, 0, sizeof(loaded));
    m->l = XESIC_RETURN;

    while (fgets(line, sizeof(line), in)) {
        char *f[6], *p = line;
        size_t count = 0, n = strlen(line);
        unsigned a, b, i;

        if (n && line[n-1] == '\n') line[--n] = 0;
        if (n && line[n-1] == '\r') line[--n] = 0;
        if (!n) continue;

        while (count < 6) {
            f[count++] = p;
            p = strchr(p, '^');
            if (!p) break;
            *p++ = 0;
        }

        if (!strcmp(f[0], "H") && state == 0 && count == 4) {
            if (strlen(f[1]) > 6) goto bad;
            if (!hexval(f[2], 6, &start) || !hexval(f[3], 6, &length)) goto bad;
            if (start >= XESIC_MEMORY || length > XESIC_MEMORY - start) goto bad;
            state = 1;
        } else if (!strcmp(f[0], "T") && state == 1 && count == 4) {
            if (!hexval(f[1], 6, &a) || !hexval(f[2], 2, &b)) goto bad;
            if (!b || b > 30) goto bad;
            if (a < start || a > start + length || b > start + length - a) goto bad;
            if (strlen(f[3]) != 2 * b) goto bad;
            for (i = 0; i < b; ++i) {
                char pair[3] = {f[3][2*i], f[3][2*i+1], 0};
                unsigned value;
                if (loaded[a+i] || !hexval(pair, 2, &value)) goto bad;
                m->memory[a+i] = (uint8_t)value;
                loaded[a+i] = 1;
            }
        } else if (!strcmp(f[0], "M") && state == 1 && count == 3) {
            /* validate only: address within program, length == "05" */
            if (!hexval(f[1], 6, &a)) goto bad;
            if (strcmp(f[2], "05") != 0) goto bad;
            if (a < start || a >= start + length) goto bad;
        } else if (!strcmp(f[0], "E") && state == 1 && count == 2) {
            if (!hexval(f[1], 6, &entry)) goto bad;
            if (entry >= XESIC_MEMORY || !loaded[entry]) goto bad;
            state = 2;
        } else {
            goto bad;
        }
    }

    if (ferror(in) || state != 2) goto bad;
    m->pc = entry;
    return 1;
bad:
    fprintf(stderr, "invalid XE H/T/M/E object\n");
    return 0;
}
