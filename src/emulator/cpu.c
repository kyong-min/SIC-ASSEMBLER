#include "sic.h"
#include <inttypes.h>
static int32_t signed24(uint32_t v) {return v&0x800000u?(int32_t)v-16777216:(int32_t)v;}
static uint32_t word(const Machine *m,uint32_t a) {return (uint32_t)m->memory[a]<<16|(uint32_t)m->memory[a+1]<<8|m->memory[a+2];}
static void store(Machine *m,uint32_t a,uint32_t v) {m->memory[a]=(uint8_t)(v>>16);m->memory[a+1]=(uint8_t)(v>>8);m->memory[a+2]=(uint8_t)v;}
static int cmp(uint32_t a,uint32_t b) {return (signed24(a)>signed24(b))-(signed24(a)<signed24(b));}
int sic_run_observed(Machine *m,unsigned long limit,SicObserver observer,void *context) {
    Machine before;
    while(m->pc!=SIC_RETURN) {
        uint32_t old=m->pc,op,address,value=0;
        if(m->steps>=limit) {fprintf(stderr,"step limit exceeded\n");return 0;}
        if(m->pc>SIC_MEMORY-3) goto bounds;
        if(observer) before=*m;
        op=m->memory[m->pc];address=((uint32_t)m->memory[m->pc+1]<<8)|m->memory[m->pc+2];
        m->pc+=3; ++m->steps;
        if(op==0x4C) {m->pc=m->l;if(observer) observer(&before,m,context);continue;}
        if(address&0x8000) address=(address&0x7FFF)+m->x;
        if(address>=SIC_MEMORY) goto bounds;
        switch(op) {
        case 0x00: case 0x04: case 0x08: case 0x18: case 0x1C: case 0x20:
        case 0x24: case 0x28: case 0x2C: case 0x40: case 0x44:
            if(address>SIC_MEMORY-3) goto bounds;
            value=word(m,address);break;
        default: break;
        }
        switch(op) {
        case 0x00:m->a=value;break;
        case 0x04:m->x=value;break;
        case 0x08:m->l=value;break;
        case 0x0C:case 0x10:case 0x14:case 0xE8:
            if(address>SIC_MEMORY-3) goto bounds;
            store(m,address,op==0x0C?m->a:op==0x10?m->x:op==0x14?m->l:(m->cc<0?0x40u:m->cc>0?0x80u:0));break;
        case 0x18:m->a=(m->a+value)&0xFFFFFF;break;
        case 0x1C:m->a=(m->a-value)&0xFFFFFF;break;
        case 0x20:m->a=(uint32_t)((int64_t)signed24(m->a)*signed24(value))&0xFFFFFF;break;
        case 0x24:
            if(!value) {fprintf(stderr,"division by zero\n");return 0;}
            m->a=(uint32_t)((int64_t)signed24(m->a)/signed24(value))&0xFFFFFF;break;
        case 0x28:m->cc=cmp(m->a,value);break;
        case 0x2C:m->x=(m->x+1)&0xFFFFFF;m->cc=cmp(m->x,value);break;
        case 0x30:if(!m->cc)m->pc=address;break;
        case 0x34:if(m->cc>0)m->pc=address;break;
        case 0x38:if(m->cc<0)m->pc=address;break;
        case 0x3C:m->pc=address;break;
        case 0x40:m->a&=value;break;
        case 0x44:m->a|=value;break;
        case 0x48:m->l=m->pc;m->pc=address;break;
        case 0x50:m->a=(m->a&0xFFFF00)|m->memory[address];break;
        case 0x54:m->memory[address]=(uint8_t)m->a;break;
        case 0xE0:
            m->cc=(m->memory[address]==0||m->memory[address]==1)?-1:0;break;
        case 0xD8: {
            int c;
            if(m->memory[address]!=0) {fprintf(stderr,"RD requires device 00 (stdin)\n");return 0;}
            c=getchar();if(c==EOF) {fprintf(stderr,"device input exhausted\n");return 0;}
            m->a=(m->a&0xFFFF00)|(unsigned char)c;break;
        }
        case 0xDC:
            if(m->memory[address]!=1) {fprintf(stderr,"WD requires device 01 (stdout)\n");return 0;}
            if(putchar((int)(m->a&0xFF))==EOF) {fprintf(stderr,"device output failed\n");return 0;}break;
        default:fprintf(stderr,"unsupported SIC opcode %02" PRIX32 " at %04" PRIX32 "\n",op,old);return 0;
        }
        if(observer) observer(&before,m,context);
    }
    return 1;
bounds:fprintf(stderr,"SIC memory address out of range\n");return 0;
}

int sic_run(Machine *m,unsigned long limit) {return sic_run_observed(m,limit,NULL,NULL);}
