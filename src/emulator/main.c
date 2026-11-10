#include "sic.h"
#include <stdlib.h>
#include <errno.h>
#include <inttypes.h>
static int value(const char *s,int base,unsigned long *v) {
    char *end;errno=0;*v=strtoul(s,&end,base);return *s&&*s!='-'&&!errno&&!*end;
}
int main(int argc,char **argv) {
    Machine m;FILE *f;unsigned long limit=100000,i;
    if(argc<2) {fprintf(stderr,"usage: %s object [step-limit [dump-start-hex dump-length-hex]]\n",argv[0]);return 2;}
    if(argc!=2&&argc!=3&&argc!=5) return 2;
    if(argc>=3&&(!value(argv[2],10,&limit)||!limit)) return 2;
    f=fopen(argv[1],"r");if(!f) {perror(argv[1]);return 2;}
    if(!sic_load(f,&m)) {fclose(f);return 1;} fclose(f);
    if(!sic_run(&m,limit)) return 1;
    printf("A=%06" PRIX32 " X=%06" PRIX32 " L=%06" PRIX32 " PC=%06" PRIX32 " CC=%d STEPS=%lu\n",m.a,m.x,m.l,m.pc,m.cc,m.steps);
    if(argc==5) {
        unsigned long start,length;
        if(!value(argv[3],16,&start)||!value(argv[4],16,&length)||start>=SIC_MEMORY||length>SIC_MEMORY-start) return 2;
        printf("MEM[%04lX:%04lX]=",start,length);
        for(i=0;i<length;++i) printf("%02X",m.memory[start+i]);
        putchar('\n');
    }
    return 0;
}
