#include "pass1.h"
#include <string.h>
#include <stdlib.h>
/* Output prefix names all persistent files for one assembly. */
static FILE *open_output(const char *prefix,const char *suffix) {
    char path[4096]; FILE *f;
    if (snprintf(path,sizeof(path),"%s.%s",prefix,suffix)>=(int)sizeof(path)) return NULL;
    f=fopen(path,"w"); if(!f) perror(path); return f;
}
int main(int argc,char **argv) {
    FILE *in,*parsed,*inter,*sym,*meta,*err;
    char line[2048]; Statement s; int lineno=0,loc=0,start=0,seen=0,ended=0,errors=0;
    if(argc!=3) { fprintf(stderr,"usage: %s source output-prefix\n",argv[0]); return 2; }
    in=fopen(argv[1],"r"); if(!in) {perror(argv[1]); return 2;}
    parsed=open_output(argv[2],"parsed.tsv"); inter=open_output(argv[2],"intermediate.tsv");
    sym=open_output(argv[2],"symtab.tsv"); meta=open_output(argv[2],"meta.txt"); err=open_output(argv[2],"errors.txt");
    if(!parsed||!inter||!sym||!meta||!err) return 2;
#define ERROR(msg) do { fprintf(err,"line %d: %s\n",lineno,msg); ++errors; } while(0)
    while(fgets(line,sizeof(line),in)) {
        int status,size,added;
        ++lineno;
        if(!strchr(line,'\n') && !feof(in)) { int c; while((c=fgetc(in))!='\n'&&c!=EOF) {} ERROR("line too long"); continue; }
        status=parse_line(line,&s); if(!status) continue;
        if(status<0) { ERROR("invalid statement"); continue; }
        fprintf(parsed,"%d\t%s\t%s\t%s\n",lineno,s.label,s.op,s.operand);
        if(ended) { ERROR("statement after END"); continue; }
        if(!strcmp(s.op,"START")) {
            if(seen) { ERROR("START must be first statement"); continue; }
            seen=1;
            if(!number(s.operand,16,&start)||start>0x7FFF) {start=0; ERROR("invalid START address");}
            loc=start;
            fprintf(inter,"%d\t%04X\t%s\t%s\t%s\n",lineno,loc,s.label,s.op,s.operand); continue;
        }
        seen=1;
        fprintf(inter,"%d\t%04X\t%s\t%s\t%s\n",lineno,loc,s.label,s.op,s.operand);
        if(!strcmp(s.op,"END")) { ended=1; continue; }
        size=operation_size(&s);
        if(size<0) { ERROR("invalid operation or directive operand"); continue; }
        if(loc>0x7FFF || size>0x8000-loc) { ERROR("SIC address space exceeded"); continue; }
        if(*s.label) {
            added=symbol_add(s.label,loc);
            if(!added) ERROR("duplicate label");
            else if(added<0) ERROR("invalid label or symbol table full");
        }
        loc+=size;
    }
    if(ferror(in)) ERROR("input read failed");
    if(!ended) ERROR("missing END");
    symbol_write(sym);
    fprintf(meta,"START=%04X\nLENGTH=%04X\nERRORS=%d\n",start,loc-start,errors);
    fclose(in);
    if(fclose(parsed)|fclose(inter)|fclose(sym)|fclose(meta)|fclose(err)) return 2;
    return errors?1:0;
}
