#include "pass2.h"
#include <string.h>
#include <stdlib.h>
#include <errno.h>
int resolve(const Symbols *syms,const char *name,unsigned *address) {
    size_t i;
    for(i=0;i<syms->count;++i) if(!strcmp(name,syms->symbols[i].name)) {
        *address=syms->symbols[i].address; return *address<=0x7FFF;
    }
    return 0;
}
int encode(const char *op,const char *operand,const Symbols *syms,
           unsigned char *bytes,size_t *size,char *error) {
    static const struct {const char *name; unsigned code;} ops[]={
        {"ADD",0x18},{"AND",0x40},{"COMP",0x28},{"DIV",0x24},{"J",0x3C},
        {"JEQ",0x30},{"JGT",0x34},{"JLT",0x38},{"JSUB",0x48},{"LDA",0},
        {"LDCH",0x50},{"LDL",0x08},{"LDX",0x04},{"MUL",0x20},{"OR",0x44},
        {"RD",0xD8},{"RSUB",0x4C},{"STA",0x0C},{"STCH",0x54},{"STL",0x14},
        {"STSW",0xE8},{"STX",0x10},{"SUB",0x1C},{"TD",0xE0},{"TIX",0x2C},{"WD",0xDC}};
    size_t i,n=strlen(operand); unsigned address=0; char name[1024];
    *size=0;
    if(!strcmp(op,"START")||!strcmp(op,"END")||!strcmp(op,"RESW")||!strcmp(op,"RESB")) return 1;
    if(!strcmp(op,"WORD")) {
        char *end; long v; errno=0; v=strtol(operand,&end,10);
        if(!*operand||*end||errno||v< -8388608||v>8388607) goto invalid;
        address=(unsigned)v & 0xFFFFFF;
        bytes[0]=(unsigned char)(address>>16); bytes[1]=(unsigned char)(address>>8); bytes[2]=(unsigned char)address; *size=3; return 1;
    }
    if(!strcmp(op,"BYTE")) {
        if(n<3||operand[1]!='\''||operand[n-1]!='\'') goto invalid;
        if(operand[0]=='C') { *size=n-3; memcpy(bytes,operand+2,*size); return 1; }
        if(operand[0]=='X'&&(n-3)%2==0) {
            for(i=2;i<n-1;i+=2) {
                char pair[3]={operand[i],operand[i+1],0},*end; unsigned long v=strtoul(pair,&end,16);
                if(*end) goto invalid;
                bytes[(*size)++]=(unsigned char)v;
            } return 1;
        } goto invalid;
    }
    for(i=0;i<sizeof(ops)/sizeof(ops[0]);++i) if(!strcmp(op,ops[i].name)) {
        unsigned indexed=0;
        if(!strcmp(op,"RSUB")) { if(n) goto invalid; }
        else {
            if(n>=sizeof(name)) goto invalid;
            strcpy(name,operand);
            if(n>=2&&!strcmp(name+n-2,",X")) {name[n-2]=0; indexed=0x8000;}
            if(!*name||strchr(name,',')) goto invalid;
            if(!resolve(syms,name,&address)) {snprintf(error,256,"undefined symbol: %.200s",name); return 0;}
        }
        address|=indexed;
        bytes[0]=(unsigned char)ops[i].code; bytes[1]=(unsigned char)(address>>8); bytes[2]=(unsigned char)address; *size=3; return 1;
    }
invalid:
    snprintf(error,256,"invalid operation or operand"); *size=0; return 0;
}
