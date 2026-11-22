#include "sic.h"
#include <stdlib.h>
#include <errno.h>
#include <inttypes.h>
static int value(const char *s,int base,unsigned long *v) {
    char *end;errno=0;*v=strtoul(s,&end,base);return *s&&*s!='-'&&!errno&&!*end;
}
static void trace_step(const Machine *before,const Machine *after,void *context) {
    FILE *out=context;unsigned int i;int first=1;
    if(after->steps>2000) return;
    if(before->steps==0) {
        fputs("{\"initialMemory\":\"",out);
        for(i=0;i<SIC_MEMORY;++i) fprintf(out,"%02X",before->memory[i]);
        fputs("\"}\n",out);
    }
    fprintf(out,"{\"pc\":%u,\"opcode\":%u,\"rawAddress\":%u,\"before\":[%u,%u,%u,%u,%d],\"after\":[%u,%u,%u,%u,%d],\"changes\":[",
        before->pc,before->memory[before->pc],
        ((unsigned int)before->memory[before->pc+1]<<8)|before->memory[before->pc+2],
        before->a,before->x,before->l,before->pc,before->cc,
        after->a,after->x,after->l,after->pc,after->cc);
    for(i=0;i<SIC_MEMORY;++i) if(before->memory[i]!=after->memory[i]) {
        fprintf(out,"%s[%u,%u]",first?"":",",i,after->memory[i]);first=0;
    }
    fputs("]}\n",out);
}
int main(int argc,char **argv) {
    Machine m;FILE *f;unsigned long limit=100000,i;
    if(argc<2) {fprintf(stderr,"usage: %s object [step-limit [dump-start-hex dump-length-hex]]\n",argv[0]);return 2;}
    if(argc!=2&&argc!=3&&argc!=5&&argc!=6) return 2;
    if(argc>=3&&(!value(argv[2],10,&limit)||!limit)) return 2;
    f=fopen(argv[1],"r");if(!f) {perror(argv[1]);return 2;}
    if(!sic_load(f,&m)) {fclose(f);return 1;} fclose(f);
    if(argc==6) {
        FILE *trace=fopen(argv[5],"w");int ok;
        if(!trace) {perror(argv[5]);return 2;}
        ok=sic_run_observed(&m,limit,trace_step,trace);fclose(trace);
        if(!ok) return 1;
    } else if(!sic_run(&m,limit)) return 1;
    printf("A=%06" PRIX32 " X=%06" PRIX32 " L=%06" PRIX32 " PC=%06" PRIX32 " CC=%d STEPS=%lu\n",m.a,m.x,m.l,m.pc,m.cc,m.steps);
    if(argc>=5) {
        unsigned long start,length;
        if(!value(argv[3],16,&start)||!value(argv[4],16,&length)||start>=SIC_MEMORY||length>SIC_MEMORY-start) return 2;
        printf("MEM[%04lX:%04lX]=",start,length);
        for(i=0;i<length;++i) printf("%02X",m.memory[start+i]);
        putchar('\n');
    }
    return 0;
}
