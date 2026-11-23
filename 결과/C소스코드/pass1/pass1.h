#ifndef PASS1_H
#define PASS1_H
#include <stdio.h>
typedef struct { char label[256], op[256], operand[1024]; } Statement;
int parse_line(char *line, Statement *s);
int operation_size(const Statement *s);
int number(const char *s, int base, int *value);
int symbol_add(const char *name, int address);
void symbol_write(FILE *out);
#endif
