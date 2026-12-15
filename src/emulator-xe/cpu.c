#include "xesic.h"
#include <inttypes.h>

/* ---- format tables ---- */
static const uint8_t fmt1_ops[] = {0xC0,0xC4,0xC8,0xF0,0xF4,0xF8};
static const uint8_t fmt2_ops[] = {0x90,0x94,0x98,0x9C,0xA0,0xA4,0xA8,0xAC,0xB0,0xB4,0xB8};

static int is_fmt1(uint8_t op) {
    size_t i;
    for (i = 0; i < sizeof(fmt1_ops); ++i) if (fmt1_ops[i] == op) return 1;
    return 0;
}
static int is_fmt2(uint8_t op) {
    size_t i;
    for (i = 0; i < sizeof(fmt2_ops); ++i) if (fmt2_ops[i] == op) return 1;
    return 0;
}

/* ---- helpers ---- */
static int32_t s24(uint32_t v) {
    return (v & 0x800000u) ? (int32_t)v - 16777216 : (int32_t)v;
}
static uint32_t rd_word(const XeMachine *m, uint32_t a) {
    return (uint32_t)m->memory[a]<<16 | (uint32_t)m->memory[a+1]<<8 | m->memory[a+2];
}
static void wr_word(XeMachine *m, uint32_t a, uint32_t v) {
    m->memory[a]   = (uint8_t)(v>>16);
    m->memory[a+1] = (uint8_t)(v>>8);
    m->memory[a+2] = (uint8_t)v;
}
static int cmp24(uint32_t a, uint32_t b) {
    return (s24(a) > s24(b)) - (s24(a) < s24(b));
}

/* ---- register access by number (0-9) ---- */
static uint32_t getreg(const XeMachine *m, int r) {
    switch(r) {
    case 0: return m->a; case 1: return m->x; case 2: return m->l;
    case 3: return m->b; case 4: return m->s; case 5: return m->t;
    case 8: return m->pc; default: return 0;
    }
}
static void setreg(XeMachine *m, int r, uint32_t v) {
    v &= 0xFFFFFFu;
    switch(r) {
    case 0: m->a=v; break; case 1: m->x=v; break; case 2: m->l=v; break;
    case 3: m->b=v; break; case 4: m->s=v; break; case 5: m->t=v; break;
    case 8: m->pc=v; break;
    }
}

/* 24-bit rotate left */
static uint32_t rotl24(uint32_t v, int n) {
    v &= 0xFFFFFFu; n %= 24;
    return n ? ((v << n) | (v >> (24 - n))) & 0xFFFFFFu : v;
}

/* load a 24-bit word from memory, with bounds check */
#define LOAD_WORD(dst, addr) \
    do { if ((addr) + 2 >= XESIC_MEMORY) goto bounds; (dst) = rd_word(m, (addr)); } while(0)

int xesic_run_observed(XeMachine *m, unsigned long limit, XeObserver obs, void *ctx) {
    XeMachine before;

    while (m->pc != XESIC_RETURN) {
        uint32_t old_pc = m->pc;
        uint8_t b0, b1, b2, b3;
        uint8_t raw_op;
        int fmt;
        uint32_t opcode = 0;
        int n_bit, i_bit, x_bit = 0, b_bit, p_bit, e_bit;
        uint32_t ea = 0;
        int is_imm = 0;

        if (m->steps >= limit) { fprintf(stderr, "step limit exceeded\n"); return 0; }
        if (m->pc >= XESIC_MEMORY) goto bounds;

        if (obs) before = *m;

        b0 = m->memory[m->pc];
        raw_op = b0;
        b1 = b2 = b3 = 0;

        if (is_fmt1(raw_op)) {
            fmt = 1;
        } else if (is_fmt2(raw_op)) {
            fmt = 2;
        } else {
            opcode = raw_op & 0xFCu;
            if (m->pc + 2 >= XESIC_MEMORY) goto bounds;
            b1 = m->memory[m->pc+1];
            b2 = m->memory[m->pc+2];
            e_bit = (b1 >> 4) & 1;
            fmt = e_bit ? 4 : 3;
        }

        m->pc += (uint32_t)fmt;
        ++m->steps;

        /* ---- FORMAT 1 ---- */
        if (fmt == 1) {
            switch (raw_op) {
            case 0xC0: /* FLOAT: (F) <- (A) as float — F register unsupported, treat as no-op */
            case 0xC4: /* FIX:   (A) <- (int)(F)   — F register unsupported, treat as no-op */
            case 0xC8: /* NORM:  normalize F        — no-op */
                break;
            default:   /* HIO, SIO, TIO: privileged I/O */
                fprintf(stderr, "unsupported: privileged opcode %02X at %06" PRIX32 "\n", raw_op, old_pc);
                return 0;
            }
            if (obs) obs(&before, m, ctx);
            continue;
        }

        /* ---- FORMAT 2 ---- */
        if (fmt == 2) {
            int r1, r2, cnt;
            uint32_t v1, v2;
            if (old_pc + 1 >= XESIC_MEMORY) goto bounds;
            b1 = m->memory[old_pc + 1];
            r1 = (b1 >> 4) & 0xF;
            r2 = b1 & 0xF;
            v1 = getreg(m, r1);
            v2 = getreg(m, r2);
            switch (raw_op) {
            case 0xB4: setreg(m, r1, 0); break;                              /* CLEAR */
            case 0xAC: setreg(m, r2, v1); break;                             /* RMO   */
            case 0x90: setreg(m, r2, (v2+v1)&0xFFFFFFu); break;              /* ADDR  */
            case 0x94: setreg(m, r2, (v2-v1)&0xFFFFFFu); break;              /* SUBR  */
            case 0x98: setreg(m, r2, (uint32_t)((int64_t)s24(v2)*s24(v1))&0xFFFFFFu); break; /* MULR */
            case 0x9C:
                if (!v1) { fprintf(stderr, "division by zero\n"); return 0; }
                setreg(m, r2, (uint32_t)((int64_t)s24(v2)/s24(v1))&0xFFFFFFu); break; /* DIVR */
            case 0xA0: m->cc = cmp24(v1, v2); break;                         /* COMPR */
            case 0xB8: m->x=(m->x+1)&0xFFFFFFu; m->cc=cmp24(m->x,v1); break; /* TIXR */
            case 0xA4: cnt=r2+1; setreg(m,r1,rotl24(v1,cnt)); break;         /* SHIFTL */
            case 0xA8: { /* SHIFTR: arithmetic right */
                int32_t sv = s24(v1); sv >>= (r2+1);
                setreg(m, r1, (uint32_t)sv & 0xFFFFFFu); break; }
            case 0xB0:
                fprintf(stderr, "unsupported: SVC at %06" PRIX32 "\n", old_pc);
                return 0;
            default:
                fprintf(stderr, "unknown format-2 opcode %02X at %06" PRIX32 "\n", raw_op, old_pc);
                return 0;
            }
            if (obs) obs(&before, m, ctx);
            continue;
        }

        /* ---- FORMAT 3/4 address calculation ---- */
        n_bit = (b0 >> 1) & 1;
        i_bit = b0 & 1;
        x_bit = (b1 >> 7) & 1;
        b_bit = (b1 >> 6) & 1;
        p_bit = (b1 >> 5) & 1;
        e_bit = (b1 >> 4) & 1;

        if (n_bit == 0 && i_bit == 0) {
            /* SIC-compatible: 15-bit address, bit15 = x */
            int sx = (b1 >> 7) & 1;
            ea = ((uint32_t)(b1 & 0x7Fu) << 8) | b2;
            if (sx) ea = (ea + m->x) & 0xFFFFFFu;
            n_bit = 1; i_bit = 1; x_bit = 0;
        } else if (e_bit) {
            /* format 4: 20-bit absolute */
            if (old_pc + 3 >= XESIC_MEMORY) goto bounds;
            b3 = m->memory[old_pc + 3];
            ea = ((uint32_t)(b1 & 0x0Fu) << 16) | ((uint32_t)b2 << 8) | b3;
            if (x_bit) ea = (ea + m->x) & 0xFFFFFFu;
        } else {
            /* format 3: PC/base/direct */
            int32_t disp = (int32_t)(((uint32_t)(b1 & 0x0Fu) << 8) | b2);
            if (disp & 0x800) disp |= (int32_t)0xFFFFF000;
            if (p_bit)       ea = (uint32_t)((int32_t)m->pc + disp) & 0xFFFFFFu;
            else if (b_bit)  ea = (m->b + (uint32_t)(uint16_t)(int16_t)disp) & 0xFFFFFFu;
            else             ea = (uint32_t)(uint16_t)(int16_t)disp & 0xFFFFFFu;
            if (x_bit) ea = (ea + m->x) & 0xFFFFFFu;
        }

        /* addressing mode: immediate / indirect / simple */
        if (n_bit == 0 && i_bit == 1) {
            is_imm = 1;
        } else if (n_bit == 1 && i_bit == 0) {
            if (ea + 2 >= XESIC_MEMORY) goto bounds;
            ea = rd_word(m, ea);
        }

        /* opcode dispatch */
        {
        uint32_t v;
        switch (opcode) {
        /* ---- loads ---- */
        case 0x00: /* LDA */
            if (is_imm) m->a = ea;
            else { LOAD_WORD(v,ea); m->a = v; }
            break;
        case 0x04: /* LDX */
            if (is_imm) m->x = ea;
            else { LOAD_WORD(v,ea); m->x = v; }
            break;
        case 0x08: /* LDL */
            if (is_imm) m->l = ea;
            else { LOAD_WORD(v,ea); m->l = v; }
            break;
        case 0x68: /* LDB */
            if (is_imm) m->b = ea;
            else { LOAD_WORD(v,ea); m->b = v; }
            break;
        case 0x6C: /* LDS */
            if (is_imm) m->s = ea;
            else { LOAD_WORD(v,ea); m->s = v; }
            break;
        case 0x74: /* LDT */
            if (is_imm) m->t = ea;
            else { LOAD_WORD(v,ea); m->t = v; }
            break;
        case 0x50: /* LDCH */
            if (is_imm) m->a = (m->a & 0xFFFF00u) | (ea & 0xFFu);
            else {
                if (ea >= XESIC_MEMORY) goto bounds;
                m->a = (m->a & 0xFFFF00u) | m->memory[ea];
            }
            break;
        case 0x70: case 0x80: /* LDF/STF */
        case 0x58: case 0x5C: case 0x60: case 0x64: case 0x88:
        case 0xD0: case 0xD4: case 0xEC:
            fprintf(stderr, "unsupported: FP or privileged opcode %02" PRIX32 " at %06" PRIX32 "\n", opcode, old_pc);
            return 0;
        /* ---- stores ---- */
        case 0x0C: /* STA */
            if (is_imm) { fprintf(stderr,"store to immediate at %06"PRIX32"\n",old_pc); return 0; }
            if (ea + 2 >= XESIC_MEMORY) goto bounds;
            wr_word(m, ea, m->a); break;
        case 0x10: /* STX */
            if (is_imm) { fprintf(stderr,"store to immediate at %06"PRIX32"\n",old_pc); return 0; }
            if (ea + 2 >= XESIC_MEMORY) goto bounds;
            wr_word(m, ea, m->x); break;
        case 0x14: /* STL */
            if (is_imm) { fprintf(stderr,"store to immediate at %06"PRIX32"\n",old_pc); return 0; }
            if (ea + 2 >= XESIC_MEMORY) goto bounds;
            wr_word(m, ea, m->l); break;
        case 0x78: /* STB */
            if (is_imm) { fprintf(stderr,"store to immediate at %06"PRIX32"\n",old_pc); return 0; }
            if (ea + 2 >= XESIC_MEMORY) goto bounds;
            wr_word(m, ea, m->b); break;
        case 0x7C: /* STS */
            if (is_imm) { fprintf(stderr,"store to immediate at %06"PRIX32"\n",old_pc); return 0; }
            if (ea + 2 >= XESIC_MEMORY) goto bounds;
            wr_word(m, ea, m->s); break;
        case 0x84: /* STT */
            if (is_imm) { fprintf(stderr,"store to immediate at %06"PRIX32"\n",old_pc); return 0; }
            if (ea + 2 >= XESIC_MEMORY) goto bounds;
            wr_word(m, ea, m->t); break;
        case 0x54: /* STCH */
            if (is_imm) { fprintf(stderr,"store to immediate at %06"PRIX32"\n",old_pc); return 0; }
            if (ea >= XESIC_MEMORY) goto bounds;
            m->memory[ea] = (uint8_t)m->a; break;
        case 0xE8: /* STSW */
            if (is_imm) { fprintf(stderr,"store to immediate at %06"PRIX32"\n",old_pc); return 0; }
            if (ea + 2 >= XESIC_MEMORY) goto bounds;
            wr_word(m, ea, m->cc < 0 ? 0x40u : m->cc > 0 ? 0x80u : 0u); break;
        /* ---- arithmetic ---- */
        case 0x18: /* ADD */
            if (is_imm) v = ea; else { LOAD_WORD(v,ea); }
            m->a = (m->a + v) & 0xFFFFFFu; break;
        case 0x1C: /* SUB */
            if (is_imm) v = ea; else { LOAD_WORD(v,ea); }
            m->a = (m->a - v) & 0xFFFFFFu; break;
        case 0x20: /* MUL */
            if (is_imm) v = ea; else { LOAD_WORD(v,ea); }
            m->a = (uint32_t)((int64_t)s24(m->a)*s24(v)) & 0xFFFFFFu; break;
        case 0x24: /* DIV */
            if (is_imm) v = ea; else { LOAD_WORD(v,ea); }
            if (!v) { fprintf(stderr,"division by zero\n"); return 0; }
            m->a = (uint32_t)((int64_t)s24(m->a)/s24(v)) & 0xFFFFFFu; break;
        case 0x40: /* AND */
            if (is_imm) v = ea; else { LOAD_WORD(v,ea); }
            m->a &= v; break;
        case 0x44: /* OR */
            if (is_imm) v = ea; else { LOAD_WORD(v,ea); }
            m->a |= v; break;
        /* ---- compare ---- */
        case 0x28: /* COMP */
            if (is_imm) v = ea; else { LOAD_WORD(v,ea); }
            m->cc = cmp24(m->a, v); break;
        case 0x2C: /* TIX */
            if (is_imm) v = ea; else { LOAD_WORD(v,ea); }
            m->x = (m->x+1) & 0xFFFFFFu;
            m->cc = cmp24(m->x, v); break;
        /* ---- branches ---- */
        case 0x30: if (!m->cc)    m->pc = ea; break; /* JEQ  */
        case 0x34: if (m->cc > 0) m->pc = ea; break; /* JGT  */
        case 0x38: if (m->cc < 0) m->pc = ea; break; /* JLT  */
        case 0x3C: m->pc = ea; break;                  /* J    */
        case 0x48: m->l = m->pc; m->pc = ea; break;   /* JSUB */
        case 0x4C: m->pc = m->l; break;                /* RSUB */
        /* ---- I/O ---- */
        case 0xE0: /* TD */
            if (ea >= XESIC_MEMORY) goto bounds;
            m->cc = (m->memory[ea]==0||m->memory[ea]==1) ? -1 : 0; break;
        case 0xD8: { /* RD */
            int c;
            if (ea >= XESIC_MEMORY) goto bounds;
            if (m->memory[ea] != 0) { fprintf(stderr,"RD requires device 00 (stdin)\n"); return 0; }
            c = getchar();
            if (c == EOF) { fprintf(stderr,"device input exhausted\n"); return 0; }
            m->a = (m->a & 0xFFFF00u) | (unsigned char)c; break; }
        case 0xDC: /* WD */
            if (ea >= XESIC_MEMORY) goto bounds;
            if (m->memory[ea] != 1) { fprintf(stderr,"WD requires device 01 (stdout)\n"); return 0; }
            if (putchar((int)(m->a&0xFF))==EOF) { fprintf(stderr,"device output failed\n"); return 0; }
            break;
        default:
            fprintf(stderr, "unsupported XE opcode %02" PRIX32 " at %06" PRIX32 "\n", opcode, old_pc);
            return 0;
        }
        } /* end block for v */

        if (obs) obs(&before, m, ctx);
    }
    return 1;
bounds:
    fprintf(stderr, "XE memory address out of range\n");
    return 0;
}

int xesic_run(XeMachine *m, unsigned long limit) {
    return xesic_run_observed(m, limit, NULL, NULL);
}
