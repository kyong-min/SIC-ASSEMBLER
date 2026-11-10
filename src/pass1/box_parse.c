#include "pass1.h"
#include <ctype.h>
#include <string.h>
/* A label starts in column 1; unlabeled statements start with whitespace. */
int parse_line(char *line, Statement *s) {
    char *p = line, *start; size_t n;
    int labeled = *p && !isspace((unsigned char)*p);
    memset(s, 0, sizeof(*s));
    while (isspace((unsigned char)*p)) ++p;
    if (!*p || *p == '.') return 0;
    if (labeled) {
        start = p; while (*p && !isspace((unsigned char)*p)) ++p;
        n = (size_t)(p-start); if (n >= sizeof(s->label)) return -1;
        memcpy(s->label, start, n);
        while (isspace((unsigned char)*p)) ++p;
    }
    start = p; while (*p && !isspace((unsigned char)*p)) ++p;
    n = (size_t)(p-start); if (!n || n >= sizeof(s->op)) return -1;
    memcpy(s->op, start, n);
    while (isspace((unsigned char)*p)) ++p;
    n = strlen(p); while (n && isspace((unsigned char)p[n-1])) --n;
    if (n >= sizeof(s->operand)) return -1;
    memcpy(s->operand, p, n); return 1;
}
