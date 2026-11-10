#include "xe.h"
#include <string.h>
#include <stdlib.h>
#include <ctype.h>
#include <errno.h>
int xe_value(const XeSymbols *syms,const char *operand,unsigned *value,int *relative) {
    size_t i;char *end;unsigned long n;
    for(i=0;i<syms->count;++i) if(!strcmp(operand,syms->symbols[i].name)) {
        *value=syms->symbols[i].address;*relative=1;return 1;
    }
    if(!isdigit((unsigned char)*operand)) return 0;
    errno=0;n=strtoul(operand,&end,10);
    if(errno||*end||n>0xFFFFF) return 0;
    *value=(unsigned)n;*relative=0;return 1;
}
static int reg(const char *s) {
    static const char *names[]={"A","X","L","B","S","T","F","","PC","SW"};int i;
    for(i=0;i<10;++i) if(*names[i]&&!strcmp(s,names[i])) return i;
    return -1;
}
int xe_encode(const Statement *s,unsigned address,int base_set,unsigned base,
              const XeSymbols *syms,unsigned char *bytes,size_t *size,int *mod,char *error) {
    const XeOp *op=xe_op(s->op);char operand[1024],*right;unsigned target,flags=0,ni=3,field;int relative,extended=s->op[0]=='+';
    *size=0;*mod=0;
    if(!op) goto invalid;
    if(extended&&op->format!=3) goto invalid;
    strcpy(operand,s->operand);
    if(op->format==1) {
        if(*operand) goto invalid;
        bytes[0]=(unsigned char)op->opcode;*size=1;return 1;
    }
    if(op->format==2) {
        int r1,r2=0,v;
        right=strchr(operand,',');if(right)*right++=0;
        if(op->operands==4) {
            if(right||!number(operand,10,&v)||v>15) goto invalid;
            r1=v;
        } else {
            r1=reg(operand);if(r1<0) goto invalid;
            if(op->operands==1) {if(right) goto invalid;}
            else if(op->operands==2) {if(!right||(r2=reg(right))<0) goto invalid;}
            else {if(!right||!number(right,10,&v)||v<1||v>16) goto invalid;r2=v-1;}
        }
        bytes[0]=(unsigned char)op->opcode;bytes[1]=(unsigned char)(r1*16+r2);*size=2;return 1;
    }
    *size=extended?4:3;
    if(!op->operands) {
        if(*operand) goto invalid;
        field=0; flags=extended?1:0;goto output;
    }
    right=operand;
    if(*right=='#') {ni=1;++right;} else if(*right=='@') {ni=2;++right;}
    if(strlen(right)>=2&&!strcmp(right+strlen(right)-2,",X")) {
        if(ni!=3) goto invalid;
        right[strlen(right)-2]=0;flags=8;
    }
    if(!xe_value(syms,right,&target,&relative)) {
        snprintf(error,256,"undefined symbol or invalid value: %.180s",right);*size=0;return 0;
    }
    if(extended) {flags|=1;field=target;*mod=relative;}
    else if(!relative) {if(target>4095) goto range;field=target;}
    else {
        long displacement=(long)target-(long)(address+3);
        if(displacement>=-2048&&displacement<=2047) {flags|=2;field=(unsigned)displacement&0xFFF;}
        else if(base_set&&target>=base&&target-base<=4095) {flags|=4;field=target-base;}
        else goto range;
    }
output:
    bytes[0]=(unsigned char)(op->opcode|ni);
    if(extended) {bytes[1]=(unsigned char)(flags*16+(field>>16));bytes[2]=(unsigned char)(field>>8);bytes[3]=(unsigned char)field;}
    else {bytes[1]=(unsigned char)(flags*16+(field>>8));bytes[2]=(unsigned char)field;}
    return 1;
range:
    strcpy(error,"target out of range: use BASE or format 4");*size=0;return 0;
invalid:
    strcpy(error,"invalid XE instruction or operand");*size=0;return 0;
}
