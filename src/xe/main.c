#include "xe.h"
#include "../pass2/pass2.h"
#include <string.h>
#include <stdlib.h>
#include <ctype.h>
/* Standalone XE two-pass mode; no state is shared with basic SIC binaries. */
typedef struct {Statement s;unsigned address;int line,size;} Row;
static Row rows[8192];static size_t count;
static XeSymbols symbols;
static FILE *errors;static int failures;
static void error(int line,const char *message) {fprintf(errors,"line %d: %s\n",line,message);++failures;}
static FILE *output(const char *prefix,const char *suffix) {
    char path[4096];FILE *f;
    if(snprintf(path,sizeof(path),"%s.%s",prefix,suffix)>=(int)sizeof(path)) return NULL;
    f=fopen(path,"w");if(!f)perror(path);return f;
}
static void add_symbol(const char *name,unsigned address,int line) {
    size_t i;
    if(!isalpha((unsigned char)*name)) {error(line,"invalid label");return;}
    for(i=1;name[i];++i) if(!isalnum((unsigned char)name[i])) {error(line,"invalid label");return;}
    for(i=0;i<symbols.count;++i) if(!strcmp(name,symbols.symbols[i].name)) {error(line,"duplicate label");return;}
    if(symbols.count==4096) {error(line,"symbol table full");return;}
    strcpy(symbols.symbols[symbols.count].name,name);symbols.symbols[symbols.count++].address=address;
}
int main(int argc,char **argv) {
    FILE *in,*object,*listing,*inter,*sym,*meta,*stage,*mods;
    unsigned start=0,loc=0,entry=0,base=0;int base_set=0,seen=0,ended=0,line_no=0;
    char line[2048],program[256]="";size_t i;Text text={0};
    if(argc!=3) {fprintf(stderr,"usage: %s source output-prefix\n",argv[0]);return 2;}
    object=output(argv[2],"obj");errors=output(argv[2],"errors.txt");
    if(!object||!errors) return 2;
    in=fopen(argv[1],"r");if(!in){perror(argv[1]);fclose(object);fclose(errors);return 2;}
    while(fgets(line,sizeof(line),in)) {
        Statement s;int status,size=0;const XeOp *op;
        ++line_no;
        if(!strchr(line,'\n')&&!feof(in)) {int c;while((c=fgetc(in))!='\n'&&c!=EOF){} error(line_no,"line too long");continue;}
        status=parse_line(line,&s);if(!status)continue;
        if(status<0) {error(line_no,"invalid statement");continue;}
        if(ended) {error(line_no,"statement after END");continue;}
        if(count==8192) {error(line_no,"too many statements");break;}
        if(!strcmp(s.op,"START")) {
            int value;
            if(seen) {error(line_no,"START must be first");continue;}
            if(!number(s.operand,16,&value)||value>0xFFFFF) {error(line_no,"invalid START");value=0;}
            loc=start=(unsigned)value;strcpy(program,s.label);
        } else if(!strcmp(s.op,"END")) ended=1;
        else if(!strcmp(s.op,"BASE")||!strcmp(s.op,"NOBASE")) {
            if(*s.label) error(line_no,"label on BASE/NOBASE is not supported");
            if(!strcmp(s.op,"NOBASE")&&*s.operand) error(line_no,"NOBASE takes no operand");
        } else {
            op=xe_op(s.op);
            if(op) {
                if(s.op[0]=='+'&&op->format!=3) {error(line_no,"only format 3 supports +");continue;}
                size=s.op[0]=='+'?4:op->format;
            } else if(!strcmp(s.op,"RESW")||!strcmp(s.op,"RESB")) {
                int v;
                if(!number(s.operand,10,&v)||v>0x100000||(!strcmp(s.op,"RESW")&&v>0x100000/3)) {error(line_no,"invalid reservation");continue;}
                size=!strcmp(s.op,"RESW")?v*3:v;
            } else {
                size=operation_size(&s);
                if(size<0) {error(line_no,"unsupported directive or invalid operand");continue;}
            }
            if(loc>=0x100000||(unsigned)size>0x100000-loc) {error(line_no,"XE address space exceeded");continue;}
            if(*s.label) add_symbol(s.label,loc,line_no);
        }
        seen=1;rows[count].s=s;rows[count].address=loc;rows[count].line=line_no;rows[count++].size=size;loc+=(unsigned)size;
    }
    if(ferror(in)) { error(line_no,"input read failed"); }
    fclose(in);
    if(!ended) error(line_no,"missing END");
    listing=output(argv[2],"listing.tsv");inter=output(argv[2],"intermediate.tsv");sym=output(argv[2],"symtab.tsv");meta=output(argv[2],"meta.txt");
    if(!listing||!inter||!sym||!meta)return 2;
    for(i=0;i<symbols.count;++i) fprintf(sym,"%s\t%06X\n",symbols.symbols[i].name,symbols.symbols[i].address);
    stage=tmpfile();mods=tmpfile();if(!stage||!mods)return 2;
    text.out=stage;entry=start;fprintf(stage,"H^%-6.6s^%06X^%06X\n",program,start,loc-start);
    for(i=0;i<count;++i) {
        Row *r=&rows[i];Statement *s=&r->s;unsigned char bytes[1024];size_t n=0,j;int modification=0,relative;char message[256]="";
        fprintf(inter,"%d\t%06X\t%s\t%s\t%s\n",r->line,r->address,s->label,s->op,s->operand);
        if(!strcmp(s->op,"BASE")) {
            if(!xe_value(&symbols,s->operand,&base,&relative)) error(r->line,"undefined BASE symbol or invalid value");else base_set=1;
        } else if(!strcmp(s->op,"NOBASE")) base_set=0;
        else if(!strcmp(s->op,"END")) {
            if(*s->operand&&!xe_value(&symbols,s->operand,&entry,&relative))error(r->line,"undefined END symbol or invalid value");
            else if(entry<start||entry>=loc)error(r->line,"END entry outside program");
        } else if(!strcmp(s->op,"RESB")||!strcmp(s->op,"RESW")) text_flush(&text);
        else if(!strcmp(s->op,"WORD")) {
            long value=strtol(s->operand,NULL,10);unsigned v=(unsigned)value&0xFFFFFF;
            bytes[0]=(unsigned char)(v>>16);bytes[1]=(unsigned char)(v>>8);bytes[2]=(unsigned char)v;n=3;
        } else if(!strcmp(s->op,"BYTE")) {
            if(s->operand[0]=='C') {n=strlen(s->operand)-3;memcpy(bytes,s->operand+2,n);}
            else {size_t k;for(k=2;k<strlen(s->operand)-1;k+=2) {char pair[3]={s->operand[k],s->operand[k+1],0};bytes[n++]=(unsigned char)strtoul(pair,NULL,16);}}
        } else if(strcmp(s->op,"START")) {
            if(!xe_encode(s,r->address,base_set,base,&symbols,bytes,&n,&modification,message))error(r->line,message);
        }
        fprintf(listing,"%d\t%06X\t%s\t%s\t%s\t",r->line,r->address,s->label,s->op,s->operand);
        for(j=0;j<n;++j) { fprintf(listing,"%02X",bytes[j]); }
        fputc('\n',listing);
        if(n)text_add(&text,r->address,bytes,n);
        if(modification)fprintf(mods,"M^%06X^05\n",r->address+1);
    }
    text_flush(&text);rewind(mods);
    {int c;while((c=fgetc(mods))!=EOF)fputc(c,stage);}
    fprintf(stage,"E^%06X\n",entry);
    fprintf(meta,"START=%06X\nLENGTH=%06X\nERRORS=%d\n",start,loc-start,failures);
    if(ferror(stage)||ferror(mods)||ferror(listing)||ferror(sym)||ferror(inter)||ferror(meta))error(line_no,"output write failed");
    if(!failures) {int c;rewind(stage);while((c=fgetc(stage))!=EOF)if(fputc(c,object)==EOF){error(line_no,"object write failed");break;}}
    fclose(stage);fclose(mods);
    if(fclose(object)|fclose(errors)|fclose(listing)|fclose(inter)|fclose(sym)|fclose(meta))return 2;
    return failures?1:0;
}
