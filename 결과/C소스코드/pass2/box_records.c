#include "pass2.h"
void text_flush(Text *text) {
    size_t i;
    if(!text->size) return;
    fprintf(text->out,"T^%06X^%02X^",text->start,(unsigned)text->size);
    for(i=0;i<text->size;++i) fprintf(text->out,"%02X",text->bytes[i]);
    fputc('\n',text->out); text->size=0;
}
void text_add(Text *text,unsigned address,const unsigned char *bytes,size_t size) {
    size_t i;
    for(i=0;i<size;++i) {
        if(text->size&&(text->size==30||text->start+text->size!=address+i)) text_flush(text);
        if(!text->size) text->start=address+(unsigned)i;
        text->bytes[text->size++]=bytes[i];
    }
}
void write_listing_line(FILE *listing,int lineno,unsigned address,
                        const char *label,const char *op,const char *operand,
                        const unsigned char *bytes,size_t size) {
    size_t n;
    fprintf(listing,"%d\t%04X\t%s\t%s\t%s\t",lineno,address,label,op,operand);
    for(n=0;n<size;++n) fprintf(listing,"%02X",bytes[n]);
    fputc('\n',listing);
}
