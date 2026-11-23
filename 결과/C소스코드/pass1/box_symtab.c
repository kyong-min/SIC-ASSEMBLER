#include "pass1.h"
#include <string.h>
#include <ctype.h>
static struct { char name[256]; int address; } symbols[4096];
static int count;
int symbol_add(const char *name, int address) {
    int i; size_t j;
    if (!isalpha((unsigned char)name[0])) return -1;
    for (j=1; name[j]; ++j) if (!isalnum((unsigned char)name[j])) return -1;
    for (i=0;i<count;++i) if (!strcmp(name,symbols[i].name)) return 0;
    if (count==4096) return -1;
    strcpy(symbols[count].name,name); symbols[count++].address=address; return 1;
}
void symbol_write(FILE *out) {
    int i; for(i=0;i<count;++i) fprintf(out,"%s\t%04X\n",symbols[i].name,symbols[i].address);
}
