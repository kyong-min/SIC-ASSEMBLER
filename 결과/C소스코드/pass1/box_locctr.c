#include "pass1.h"
#include <stdlib.h>
#include <errno.h>
#include <string.h>
#include <ctype.h>
int number(const char *s, int base, int *value) {
    char *end; long v;
    if (!*s || *s == '-' || *s == '+' || isspace((unsigned char)*s)) return 0;
    errno = 0; v = strtol(s, &end, base);
    if (errno || *end || v < 0 || v > 0xFFFFFF) return 0;
    *value = (int)v; return 1;
}
int operation_size(const Statement *s) {
    static const char *ops[] = {"ADD","AND","COMP","DIV","J","JEQ","JGT","JLT","JSUB","LDA","LDCH","LDL","LDX","MUL","OR","RD","RSUB","STA","STCH","STL","STSW","STX","SUB","TD","TIX","WD"};
    int v; size_t i, n = strlen(s->operand);
    for (i=0; i<sizeof(ops)/sizeof(ops[0]); ++i) if (!strcmp(s->op,ops[i])) return 3;
    if (!strcmp(s->op,"WORD")) {
        char *end; long w; errno=0; w=strtol(s->operand,&end,10);
        return *s->operand && !errno && !*end && w>=-8388608 && w<=8388607 ? 3 : -1;
    }
    if (!strcmp(s->op,"RESW") || !strcmp(s->op,"RESB")) {
        if (!number(s->operand,10,&v)) return -1;
        if (!strcmp(s->op,"RESW")) { if (v>0x8000/3) return -1; v*=3; }
        return v;
    }
    if (!strcmp(s->op,"BYTE") && n>=3 && s->operand[1]=='\'' && s->operand[n-1]=='\'') {
        if (s->operand[0]=='C') return (int)n-3;
        if (s->operand[0]=='X' && (n-3)%2==0) {
            for(i=2;i<n-1;++i) if (!isxdigit((unsigned char)s->operand[i])) return -1;
            return (int)(n-3)/2;
        }
    }
    return -1;
}
