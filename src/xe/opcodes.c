#include "xe.h"
#include <string.h>
/* operands: 0 none, 1 one register, 2 two registers, 3 shift, 4 SVC, 5 memory */
static const XeOp ops[]={
{"ADD",0x18,3,5},{"ADDF",0x58,3,5},{"ADDR",0x90,2,2},{"AND",0x40,3,5},
{"CLEAR",0xB4,2,1},{"COMP",0x28,3,5},{"COMPF",0x88,3,5},{"COMPR",0xA0,2,2},
{"DIV",0x24,3,5},{"DIVF",0x64,3,5},{"DIVR",0x9C,2,2},{"FIX",0xC4,1,0},
{"FLOAT",0xC0,1,0},{"HIO",0xF4,1,0},{"J",0x3C,3,5},{"JEQ",0x30,3,5},
{"JGT",0x34,3,5},{"JLT",0x38,3,5},{"JSUB",0x48,3,5},{"LDA",0x00,3,5},
{"LDB",0x68,3,5},{"LDCH",0x50,3,5},{"LDF",0x70,3,5},{"LDL",0x08,3,5},
{"LDS",0x6C,3,5},{"LDT",0x74,3,5},{"LDX",0x04,3,5},{"LPS",0xD0,3,5},
{"MUL",0x20,3,5},{"MULF",0x60,3,5},{"MULR",0x98,2,2},{"NORM",0xC8,1,0},
{"OR",0x44,3,5},{"RD",0xD8,3,5},{"RMO",0xAC,2,2},{"RSUB",0x4C,3,0},
{"SHIFTL",0xA4,2,3},{"SHIFTR",0xA8,2,3},{"SIO",0xF0,1,0},{"SSK",0xEC,3,5},
{"STA",0x0C,3,5},{"STB",0x78,3,5},{"STCH",0x54,3,5},{"STF",0x80,3,5},
{"STI",0xD4,3,5},{"STL",0x14,3,5},{"STS",0x7C,3,5},{"STSW",0xE8,3,5},
{"STT",0x84,3,5},{"STX",0x10,3,5},{"SUB",0x1C,3,5},{"SUBF",0x5C,3,5},
{"SUBR",0x94,2,2},{"SVC",0xB0,2,4},{"TD",0xE0,3,5},{"TIO",0xF8,1,0},
{"TIX",0x2C,3,5},{"TIXR",0xB8,2,1},{"WD",0xDC,3,5}};
const XeOp *xe_op(const char *name) {
    size_t i; if(*name=='+') ++name;
    for(i=0;i<sizeof(ops)/sizeof(ops[0]);++i) if(!strcmp(name,ops[i].name)) return &ops[i];
    return NULL;
}
