#ifndef XE_H
#define XE_H
#include <stddef.h>
#include "../pass1/pass1.h"
typedef struct {const char *name; unsigned opcode; int format; int operands;} XeOp;
typedef struct {char name[256]; unsigned address;} XeSymbol;
typedef struct {XeSymbol symbols[4096]; size_t count;} XeSymbols;
const XeOp *xe_op(const char *name);
int xe_value(const XeSymbols *syms,const char *operand,unsigned *value,int *relative);
int xe_encode(const Statement *s,unsigned address,int base_set,unsigned base,
              const XeSymbols *syms,unsigned char *bytes,size_t *size,int *mod,char *error);
#endif
