#ifndef PASS2_H
#define PASS2_H
#include <stdio.h>
#include <stddef.h>
typedef struct {char name[256]; unsigned address;} Symbol;
typedef struct {Symbol symbols[4096]; size_t count;} Symbols;
int encode(const char *op, const char *operand, const Symbols *syms,
           unsigned char *bytes, size_t *size, char *error);
int resolve(const Symbols *syms, const char *name, unsigned *address);
typedef struct {FILE *out; unsigned start; size_t size; unsigned char bytes[30];} Text;
void text_flush(Text *text);
void text_add(Text *text, unsigned address, const unsigned char *bytes, size_t size);
void write_listing_line(FILE *listing, int lineno, unsigned address,
                        const char *label, const char *op, const char *operand,
                        const unsigned char *bytes, size_t size);
#endif
