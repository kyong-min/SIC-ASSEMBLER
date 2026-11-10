#include "pass2.h"
#include <string.h>
#include <stdlib.h>
static FILE *file(const char *prefix,const char *suffix,const char *mode) {
    char path[4096]; FILE *f;
    if(snprintf(path,sizeof(path),"%s.%s",prefix,suffix)>=(int)sizeof(path)) return NULL;
    f=fopen(path,mode); if(!f) perror(path); return f;
}
int main(int argc,char **argv) {
    FILE *meta,*sym,*in,*listing,*errors,*object;
    Symbols syms={0}; Text text={0};
    unsigned start,length,entry,address; int prior,fail=0,ended=0,lineno;
    char line[4096],name[256],program[256]="",error[256];
    if(argc!=3) {fprintf(stderr,"usage: %s pass1-prefix output-prefix\n",argv[0]);return 2;}
    /* Invalidate a previous object before processing any inputs. */
    object=file(argv[2],"obj","w"); if(!object) return 2;
    meta=file(argv[1],"meta.txt","r"); if(!meta) {fclose(object);return 2;}
    if(fscanf(meta,"START=%x\nLENGTH=%x\nERRORS=%d",&start,&length,&prior)!=3||prior||start>0x7FFF||length>0x8000-start) {
        fprintf(stderr,"invalid or unsuccessful PASS 1 metadata\n"); fclose(meta);fclose(object);return 1;
    } fclose(meta); entry=start;
    sym=file(argv[1],"symtab.tsv","r"); if(!sym) {fclose(object);return 2;}
    while(fgets(line,sizeof(line),sym)) {
        if(syms.count==4096||sscanf(line,"%255s %x",name,&address)!=2||address>0x7FFF) {fclose(sym);fclose(object);return 2;}
        strcpy(syms.symbols[syms.count].name,name);syms.symbols[syms.count++].address=address;
    } fclose(sym);
    in=file(argv[1],"intermediate.tsv","r"); listing=file(argv[2],"listing.tsv","w"); errors=file(argv[2],"errors.txt","w");
    if(!in||!listing||!errors) {fclose(object);return 2;}
    /* Stage object records; copy to final file only if every statement succeeds. */
    text.out=tmpfile(); if(!text.out) return 2;
    fprintf(text.out,"H^%-6.6s^%06X^%06X\n",program,start,length);
    while(fgets(line,sizeof(line),in)) {
        char *fields[5],*p=line; size_t i,n,sz=0; unsigned char bytes[1024];
        for(i=0;i<5;++i) {
            fields[i]=p;
            if(i<4) {p=strchr(p,'\t');if(!p) break;*p++=0;}
        }
        if(i!=5) {fprintf(errors,"malformed intermediate record\n"); fail=1;continue;}
        p=strchr(fields[4],'\n');if(p)*p=0;
        if(sscanf(fields[0],"%d",&lineno)!=1||sscanf(fields[1],"%x",&address)!=1||address>0x8000) {fail=1;continue;}
        if(!strcmp(fields[3],"START")) {
            strcpy(program,fields[2]);
            rewind(text.out); fprintf(text.out,"H^%-6.6s^%06X^%06X\n",program,start,length);
        }
        error[0]=0;
        if(ended) {strcpy(error,"statement after END");}
        else if(!encode(fields[3],fields[4],&syms,bytes,&sz,error)) {sz=0;}
        if(!strcmp(fields[3],"END")) {
            ended=1;
            if(*fields[4]&&!resolve(&syms,fields[4],&entry)) snprintf(error,sizeof(error),"undefined entry symbol: %.200s",fields[4]);
        }
        if(error[0]) {fprintf(errors,"line %d: %s\n",lineno,error); fail=1;}
        fprintf(listing,"%d\t%04X\t%s\t%s\t%s\t",lineno,address,fields[2],fields[3],fields[4]);
        for(n=0;n<sz;++n) fprintf(listing,"%02X",bytes[n]);
        fputc('\n',listing);
        if(!strcmp(fields[3],"RESB")||!strcmp(fields[3],"RESW")) text_flush(&text);
        if(sz) text_add(&text,address,bytes,sz);
    }
    if(!ended) {fprintf(errors,"missing END\n");fail=1;}
    text_flush(&text);fprintf(text.out,"E^%06X\n",entry);
    if(ferror(in)||ferror(text.out)||ferror(listing)||ferror(errors)) fail=1;
    if(!fail) {
        int c; rewind(text.out); while((c=fgetc(text.out))!=EOF) if(fputc(c,object)==EOF) {fail=1;break;}
    }
    fclose(in);fclose(text.out);
    if(fclose(listing)|fclose(errors)|fclose(object)) return 2;
    return fail?1:0;
}
