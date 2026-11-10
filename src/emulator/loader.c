#include "sic.h"
#include <string.h>
#include <ctype.h>
static int hex(const char *s,size_t n,unsigned *v) {
    size_t i; *v=0;
    if(strlen(s)!=n) return 0;
    for(i=0;i<n;++i) {
        unsigned c=(unsigned char)s[i],d;
        if(c>='0'&&c<='9') d=c-'0';
        else if(c>='A'&&c<='F') d=c-'A'+10;
        else if(c>='a'&&c<='f') d=c-'a'+10;
        else return 0;
        *v=*v*16+d;
    } return 1;
}
int sic_load(FILE *in,Machine *m) {
    char line[256]; unsigned start=0,length=0,entry=0; int state=0;
    unsigned char loaded[SIC_MEMORY]={0};
    memset(m,0,sizeof(*m)); m->l=SIC_RETURN;
    while(fgets(line,sizeof(line),in)) {
        char *f[5],*p=line; size_t count=0,n=strlen(line); unsigned a,b,i;
        if(n&&line[n-1]=='\n') line[--n]=0;
        if(n&&line[n-1]=='\r') line[--n]=0;
        if(!n) continue;
        while(count<5) { f[count++]=p; p=strchr(p,'^'); if(!p) break; *p++=0; }
        if(p||state==2) goto bad;
        if(!strcmp(f[0],"H")&&state==0&&count==4) {
            if(strlen(f[1])!=6||!hex(f[2],6,&start)||!hex(f[3],6,&length)||start>=SIC_MEMORY||length>SIC_MEMORY-start) goto bad;
            state=1;
        } else if(!strcmp(f[0],"T")&&state==1&&count==4) {
            if(!hex(f[1],6,&a)||!hex(f[2],2,&b)||!b||b>30||a<start||a>start+length||b>start+length-a||strlen(f[3])!=2*b) goto bad;
            for(i=0;i<b;++i) {
                char pair[3]={f[3][2*i],f[3][2*i+1],0}; unsigned value;
                if(loaded[a+i]||!hex(pair,2,&value)) goto bad;
                m->memory[a+i]=(uint8_t)value; loaded[a+i]=1;
            }
        } else if(!strcmp(f[0],"E")&&state==1&&count==2) {
            if(!hex(f[1],6,&entry)||entry>=SIC_MEMORY||!loaded[entry]) goto bad;
            state=2;
        } else goto bad;
    }
    if(ferror(in)||state!=2) goto bad;
    m->pc=entry; return 1;
bad:
    fprintf(stderr,"invalid SIC H/T/E object\n");return 0;
}
