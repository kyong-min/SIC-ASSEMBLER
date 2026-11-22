#!/usr/bin/env python3
"""100 assembler + 100 emulator cases, isolated artifacts and ten retained inputs each.

Oracles use explicit fixture layouts, ISA opcode constants and closed-form arithmetic.
They never read production opcode tables or generate expectations from CLI outputs.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile

from cli_adapter import Backend

ROOT = Path(__file__).resolve().parent.parent
MASK = 0xFFFFFF
# Independent ISA constants, not imported from the assembler.
OPS = {'LDA': 0x00, 'LDX': 0x04, 'LDL': 0x08, 'STA': 0x0C, 'STX': 0x10,
       'STL': 0x14, 'ADD': 0x18, 'SUB': 0x1C, 'MUL': 0x20, 'DIV': 0x24,
       'COMP': 0x28, 'TIX': 0x2C, 'JEQ': 0x30, 'JGT': 0x34, 'JLT': 0x38,
       'J': 0x3C, 'AND': 0x40, 'OR': 0x44, 'JSUB': 0x48, 'RSUB': 0x4C,
       'LDCH': 0x50, 'STCH': 0x54, 'RD': 0xD8, 'WD': 0xDC, 'TD': 0xE0, 'STSW': 0xE8}


def word(v):
    return (v & MASK).to_bytes(3, 'big')


def instruction(op, address=0, indexed=False):
    return bytes([OPS[op]]) + (address | (0x8000 if indexed else 0)).to_bytes(2, 'big')


def signed(v):
    v &= MASK
    return v if v < 0x800000 else v - 0x1000000


def records(name, start, length, segments, entry, modifications=()):
    rows = [f'H^{name:<6.6}^{start:06X}^{length:06X}']
    for address, data in segments:
        for offset in range(0, len(data), 30):
            part = data[offset:offset + 30]
            rows.append(f'T^{address + offset:06X}^{len(part):02X}^{part.hex().upper()}')
    rows.extend(f'M^{address:06X}^05' for address in modifications)
    rows.append(f'E^{entry:06X}')
    return '\n'.join(rows) + '\n'


class Spec:
    """Explicit-width fixture description, not an assembly source parser."""
    def __init__(self, name, start, mode='sic'):
        self.name, self.start, self.loc, self.mode = name, start, start, mode
        self.rows = [(name, 'START', f'{start:X}', 0, None, start)]
        self.symbols = []
        self.mods = []

    def add(self, label, op, operand='', size=0, data=None):
        if label:
            self.symbols.append((label, self.loc))
        self.rows.append((label, op, str(operand), size, data, self.loc))
        self.loc += size

    def end(self, entry='FIRST'):
        self.rows.append(('', 'END', entry, 0, None, self.loc))
        return self

    @property
    def source(self):
        return ''.join(f'{label or "     "} {op}{" " + operand if operand else ""}\n'
                       for label, op, operand, *_ in self.rows)

    def expected(self):
        width = 4 if self.mode == 'sic' else 6
        intermediate, listing, parsed, segments = [], [], [], []
        address, buffer = None, b''
        for line, (label, op, operand, _, data, loc) in enumerate(self.rows, 1):
            columns = [str(line), f'{loc:0{width}X}', label, op, operand]
            intermediate.append('\t'.join(columns))
            listing.append('\t'.join(columns + [data.hex().upper() if data else '']))
            parsed.append('\t'.join([str(line), label, op, operand]))
            if op in ('RESB', 'RESW'):
                if buffer:
                    segments.append((address, buffer))
                address, buffer = None, b''
            if data:
                if address is None:
                    address = loc
                buffer += data
        if buffer:
            segments.append((address, buffer))
        entry = dict(self.symbols)[self.rows[-1][2]]
        result = {'intermediate.tsv': '\n'.join(intermediate) + '\n',
                  'listing.tsv': '\n'.join(listing) + '\n',
                  'symtab.tsv': ''.join(f'{label}\t{value:0{width}X}\n' for label, value in self.symbols),
                  'meta.txt': f'START={self.start:0{width}X}\nLENGTH={self.loc-self.start:0{width}X}\nERRORS=0\n',
                  'obj': records(self.name, self.start, self.loc-self.start, segments, entry, self.mods)}
        if self.mode == 'sic':
            result['parsed.tsv'] = '\n'.join(parsed) + '\n'
        return result

    def image(self):
        memory = bytearray(32768)
        for *_, data, loc in self.rows:
            if data:
                memory[loc:loc+len(data)] = data
        return memory


def asm_cases():
    cases = []
    def append(group, spec=None, source=None, error=None, mode='sic'):
        cases.append({'group': group, 'mode': spec.mode if spec else mode,
                      'source': spec.source if spec else source, 'spec': spec, 'error': error})
    for i, value in enumerate([-8388608, -1, 0, 1, 7, 127, 255, 65535, 8388607, -21]):
        s = 0x1000 + i*32
        p = Spec(f'A{i+1:03}', s)
        for label, op, target in [('FIRST','LDA',s+12), ('','ADD',s+15), ('','STA',s+18), ('','RSUB',0)]:
            p.add(label, op, {'LDA':'VALUE','ADD':'DELTA','STA':'OUT','RSUB':''}[op], 3, instruction(op,target))
        p.add('VALUE','WORD',value,3,word(value)); p.add('DELTA','WORD',i+1,3,word(i+1)); p.add('OUT','RESW',1,3)
        append('SIC forward/WORD boundaries', p.end())
    for i in range(10):
        s=0x200+i*128; p=Spec(f'A{i+11:03}',s); target=s+3*len(OPS)
        for j, op in enumerate(OPS):
            indexed=bool((i+j)%2) and op!='RSUB'
            p.add('FIRST' if not j else '',op,'' if op=='RSUB' else 'VALUE'+(',X' if indexed else ''),3,
                  instruction(op,0 if op=='RSUB' else target,indexed))
        p.add('VALUE','WORD',i-5,3,word(i-5)); append('SIC 26 opcodes/indexed/Text limit',p.end())
    for i in range(10):
        p=Spec(f'A{i+21:03}',0x300+i*128)
        chars=bytes(65+(j+i)%26 for j in range(31+i*5)); data=bytes((j*37+i)%256 for j in range(3+i))
        p.add('FIRST','BYTE',"C'"+chars.decode()+"'",len(chars),chars)
        p.add('HEX','BYTE',"X'"+data.hex().upper()+"'",len(data),data)
        p.add('HOLE','RESB',i+1,i+1);p.add('TAIL','WORD',-i-1,3,word(-i-1));p.add('WORDS','RESW',i+1,3*(i+1))
        append('SIC BYTE/RESB/RESW/Text splitting',p.end())
    for i in range(10):
        append('SIC duplicate label',source=f'A{i+31:03} START {i*16:X}\nDUP WORD {i}\nDUP RESW 1\n      END DUP\n',error='duplicate label')
    for i in range(10):
        append('SIC undefined symbol',source=f'A{i+41:03} START {i*16:X}\nFIRST LDA MISSING{i}\n      END FIRST\n',error='undefined symbol')
    for i in range(10):
        s=0x1000+i*64;p=Spec(f'A{i+51:03}',s,'sicxe')
        p.add('FIRST','CLEAR','X',2,bytes.fromhex('B410'))
        p.add('','LDA',f'#{i*399}',3,bytes([1,(i*399)>>8,(i*399)&255]))
        p.add('','LDA','@PTR',3,bytes.fromhex('022007'))
        p.add('','LDCH','TEXT,X',3,bytes.fromhex('53A007'))
        # 2+3+3+3+4+3+2 = 20 bytes from START to SUBR.
        target=s+20
        p.add('','+JSUB','SUBR',4,bytes([0x4B,0x10|(target>>16),(target>>8)&255,target&255]));p.mods.append(s+12)
        p.add('PTR','WORD',0,3,word(0));p.add('TEXT','BYTE',"C'AB'",2,b'AB')
        p.add('SUBR','RSUB','',3,bytes.fromhex('4F0000'));append('XE formats/addressing/M record',p.end())
    for i,target in enumerate([2051,2100,2300,2500,3000,3500,4000,4094,4095,4096]):
        base=max(0,target-4095);disp=target-base;p=Spec(f'A{i+61:03}',0,'sicxe')
        p.add('','BASE',base);p.add('FIRST','LDA','FAR',3,bytes([3,0x40|(disp>>8),disp&255]))
        p.add('PAD','RESB',target-3,target-3);p.add('FAR','WORD',i,3,word(i));append('XE base-relative boundaries',p.end())
    for i,disp in enumerate([-2048,-2047,-129,-128,-6,-3,0,1,2046,2047]):
        p=Spec(f'A{i+71:03}',0,'sicxe');encoded=bytes([0x3F,0x20|((disp&0xFFF)>>8),disp&255])
        if disp==-3:
            p.add('FIRST','J','FIRST',3,encoded)
        elif disp<0:
            p.add('TARGET','WORD',1,3,word(1));gap=-disp-6
            if gap:p.add('PAD','RESB',gap,gap)
            p.add('FIRST','J','TARGET',3,encoded)
        else:
            p.add('FIRST','J','TARGET',3,encoded)
            if disp:p.add('PAD','RESB',disp,disp)
            p.add('TARGET','WORD',1,3,word(1))
        append('XE PC-relative signed boundaries',p.end())
    for i in range(10):
        p=Spec(f'A{i+81:03}',i*32,'sicxe')
        for label,op,operand,data in [('FIRST','CLEAR','X',b'\xB4\x10'),('','ADDR','A,B',b'\x90\x03'),
                ('','COMPR','T,S',b'\xA0\x54'),('','RMO','L,A',b'\xAC\x20'),
                ('','SHIFTL',f'X,{i+1}',bytes([0xA4,0x10|i])),
                ('','SHIFTR',f'T,{16-i}',bytes([0xA8,0x50|(15-i)])),
                ('','SVC',str(i),bytes([0xB0,i<<4])),('','TIXR','S',b'\xB8\x40'),
                ('','FIX','',b'\xC4'),('','FLOAT','',b'\xC0'),('','NORM','',b'\xC8'),('','RSUB','',b'\x4F\0\0')]:
            p.add(label,op,operand,len(data),data)
        append('XE formats 1/2/register/shift/SVC',p.end())
    invalid=[('FIRST LDA ABSENT','undefined symbol'),('FIRST LDA #VALUE,X\nVALUE WORD 1','invalid XE instruction'),
             ('FIRST +FIX','only format 3 supports +'),('FIRST CLEAR Q','invalid XE instruction'),
             ('FIRST SHIFTL A,0','invalid XE instruction'),('FIRST SHIFTR X,17','invalid XE instruction'),
             ('FIRST SVC 16','invalid XE instruction'),('      BASE ABSENT\nFIRST RSUB','undefined BASE'),
             ('FIRST LDA FAR\nGAP RESB 5000\nFAR WORD 1','target out of range'),
             ('FIRST RSUB\n      END FIRST\nEXTRA WORD 1','statement after END')]
    for i,(body,error) in enumerate(invalid):
        ending='' if i==9 else '      END FIRST\n'
        append('XE operand/symbol/range errors',source=f'A{i+91:03} START 0\n{body}\n{ending}',error=error,mode='sicxe')
    return cases


def emu_cases():
    cases=[]
    def append(group,p=None,a=0,x=0,cc=0,steps=0,writes=(),stdin='',device='',error=None,raw=None,limit=1000):
        memory=p.image() if p else None
        if memory is not None:
            for address,data in writes:memory[address:address+len(data)]=data
        cases.append({'group':group,'object':raw if raw is not None else p.expected()['obj'],
                      'memory':memory,'registers':{'A':f'{a&MASK:06X}','X':f'{x&MASK:06X}',
                        'L':'FFFFFF','PC':'FFFFFF','CC':cc,'STEPS':steps},
                      'stdin':stdin,'device':device,'error':error,'limit':limit})
    def spec(index):return Spec(f'E{index:03}',0x100+index*64)
    values=[-8388608,-1,0,1,127,255,65535,8388607,8388607,-8388608]
    for i,left in enumerate(values):
        p=spec(i+1);s=p.start;right=[-1,1,5,-2,1,256,-3,1,8388607,-8388608][i]
        for label,op,name,addr in [('FIRST','LDA','LEFT',s+12),('','ADD','RIGHT',s+15),('','STA','OUT',s+18),('','RSUB','',0)]:p.add(label,op,name,3,instruction(op,addr))
        p.add('LEFT','WORD',left,3,word(left));p.add('RIGHT','WORD',right,3,word(right));p.add('OUT','RESW',1,3);p.end()
        value=(left+right)&MASK
        append('ADD signed/24-bit wrap',p,a=value,steps=4,writes=[(s+18,word(value))])
    for i in range(10):
        p=spec(i+11);s=p.start;left=(-1 if i%2 else 1)*(101+i*17);factor=i+2;divisor=-(i%3+1);delta=i*11
        product=signed(left*factor);quotient=(abs(product)//abs(divisor))*(-1 if (product<0)!=(divisor<0) else 1);value=(quotient-delta)&MASK
        for label,op,name,addr in [('FIRST','LDA','LEFT',s+18),('','MUL','FACTOR',s+21),('','DIV','DIVISOR',s+24),('','SUB','DELTA',s+27),('','STA','OUT',s+30),('','RSUB','',0)]:p.add(label,op,name,3,instruction(op,addr))
        for label,v in [('LEFT',left),('FACTOR',factor),('DIVISOR',divisor),('DELTA',delta)]:p.add(label,'WORD',v,3,word(v))
        p.add('OUT','RESW',1,3);p.end();append('MUL/DIV/SUB signed truncation',p,a=value,steps=6,writes=[(s+30,word(value))])
    for i in range(10):
        p=spec(i+21);s=p.start;left=i-5;right=(i%3)-2;cc=(left>right)-(left<right);op=['JEQ','JGT','JLT'][i%3]
        taken={'JEQ':cc==0,'JGT':cc>0,'JLT':cc<0}[op];value=i+100 if taken else -i-10
        rows=[('FIRST','LDA','LEFT',24),('','COMP','RIGHT',27),('',op,'TAKEN',15),('','LDA','NO',33),('','J','FIN',18),('TAKEN','LDA','YES',30),('FIN','STA','OUT',36),('','RSUB','',None)]
        for label,op,name,offset in rows:p.add(label,op,name,3,instruction(op,s+offset if offset is not None else 0))
        for label,v in [('LEFT',left),('RIGHT',right),('YES',i+100),('NO',-i-10)]:p.add(label,'WORD',v,3,word(v))
        p.add('OUT','RESW',1,3);p.end();append('COMP/JEQ/JGT/JLT/J',p,a=value,cc=cc,steps=6 if taken else 7,writes=[(s+36,word(value))])
    for i in range(10):
        p=spec(i+31);s=p.start;n=i+1;data=bytes(65+(i+j)%26 for j in range(n))
        for label,op,name,offset,indexed in [('FIRST','LDX','ZERO',18,False),('LOOP','LDCH','DATA,X',24,True),('','STCH','OUT,X',24+n,True),('','TIX','COUNT',21,False),('','JLT','LOOP',3,False),('','RSUB','',None,False)]:p.add(label,op,name,3,instruction(op,s+offset if offset is not None else 0,indexed))
        p.add('ZERO','WORD',0,3,word(0));p.add('COUNT','WORD',n,3,word(n));p.add('DATA','BYTE',"C'"+data.decode()+"'",n,data);p.add('OUT','RESB',n,n);p.end()
        append('indexed character copy/TIX loop',p,a=data[-1],x=n,steps=2+4*n,writes=[(s+24+n,data)])
    for i in range(10):
        p=spec(i+41);s=p.start;left=i*17-83;right=501-i*3;value=left+right
        for label,op,name,offset in [('FIRST','STL','SAVE',30),('','LDA','LEFT',24),('','JSUB','SUBR',18),('','LDL','SAVE',30),('','STA','OUT',33),('','RSUB','',None),('SUBR','ADD','RIGHT',27),('','RSUB','',None)]:p.add(label,op,name,3,instruction(op,s+offset if offset is not None else 0))
        p.add('LEFT','WORD',left,3,word(left));p.add('RIGHT','WORD',right,3,word(right));p.add('SAVE','RESW',1,3);p.add('OUT','RESW',1,3);p.end()
        append('JSUB/RSUB/STL/LDL return linkage',p,a=value,steps=8,writes=[(s+30,word(-1)),(s+33,word(value))])
    for i in range(10):
        p=spec(i+51);s=p.start;initial=0x123456+i*129;mask=0xF0FF0F;extra=0x070010+i;char=128+i
        value=((initial&mask)|extra)&0xFFFF00|char
        for label,op,name,offset in [('FIRST','LDA','INITIAL',21),('','AND','MASK',24),('','OR','EXTRA',27),('','LDCH','CHAR',30),('','STCH','OUTBYTE',31),('','STA','OUTWORD',32),('','RSUB','',None)]:p.add(label,op,name,3,instruction(op,s+offset if offset is not None else 0))
        for label,v in [('INITIAL',initial),('MASK',signed(mask)),('EXTRA',extra)]:p.add(label,'WORD',v,3,word(v))
        p.add('CHAR','BYTE',f"X'{char:02X}'",1,bytes([char]));p.add('OUTBYTE','RESB',1,1);p.add('OUTWORD','RESW',1,3);p.end()
        append('AND/OR/LDCH high-byte preservation/STCH',p,a=value,steps=7,writes=[(s+31,bytes([char])+word(value))])
    for i in range(10):
        p=spec(i+61);s=p.start;seed=[-1,0,1,10,100,8388607,-8388608,17,99,5][i];limit=i*2;value=(seed+1)&MASK;cc=(signed(value)>limit)-(signed(value)<limit)
        for label,op,name,offset in [('FIRST','LDL','SAVED',21),('','STL','COPY',30),('','LDX','SEED',24),('','TIX','LIMIT',27),('','STX','XOUT',33),('','STSW','STATUS',36),('','RSUB','',None)]:p.add(label,op,name,3,instruction(op,s+offset if offset is not None else 0))
        for label,v in [('SAVED',-1),('SEED',seed),('LIMIT',limit)]:p.add(label,'WORD',v,3,word(v))
        for label in ['COPY','XOUT','STATUS']:p.add(label,'RESW',1,3)
        p.end();append('register loads/stores/TIX/SW',p,x=value,cc=cc,steps=7,writes=[(s+30,word(-1)),(s+33,word(value)),(s+36,word(0x40 if cc<0 else 0x80 if cc>0 else 0))])
    for i in range(10):
        p=spec(i+71);s=p.start;char=chr(65+i)
        for label,op,name,offset in [('FIRST','TD','INDEV',12),('','RD','INDEV',12),('','WD','OUTDEV',13),('','RSUB','',None)]:p.add(label,op,name,3,instruction(op,s+offset if offset is not None else 0))
        p.add('INDEV','BYTE',"X'00'",1,b'\0');p.add('OUTDEV','BYTE',"X'01'",1,b'\1');p.end()
        append('TD/RD/WD stdin/stdout prefix',p,a=ord(char),cc=-1,steps=4,stdin=char,device=char)
    for i in range(10):
        p=spec(i+81);s=p.start
        if i==0:
            p.add('FIRST','DIV','ZERO',3,instruction('DIV',s+6));p.add('','RSUB','',3,instruction('RSUB'));p.add('ZERO','WORD',0,3,word(0));error='division by zero'
        elif i==1:
            p.add('FIRST','J','FIRST',3,instruction('J',s));error='step limit exceeded'
        elif i==2:
            p.add('FIRST','BYTE',"X'FF0000'",3,b'\xFF\0\0');error='unsupported SIC opcode FF'
        elif i in (3,8):
            op='LDA' if i==3 else 'J';p=Spec(f'E{i+81:03}',0);p.add('FIRST',op,'EDGE',3,instruction(op,0x7FFF));p.add('PAD','RESB',32764,32764);p.add('EDGE','BYTE',"X'00'",1,b'\0');error='out of range'
        elif i==4:
            p.add('FIRST','LDX','BIG',3,instruction('LDX',s+9));p.add('','LDCH','CHAR,X',3,instruction('LDCH',s+12,True));p.add('','RSUB','',3,instruction('RSUB'));p.add('BIG','WORD',32767,3,word(32767));p.add('CHAR','BYTE',"X'41'",1,b'A');error='out of range'
        elif i in (5,6,7):
            op='WD' if i==6 else 'RD';dev=2 if i==5 else 0;p.add('FIRST',op,'DEV',3,instruction(op,s+6));p.add('','RSUB','',3,instruction('RSUB'));p.add('DEV','BYTE',f"X'{dev:02X}'",1,bytes([dev]));error={5:'RD requires device 00',6:'WD requires device 01',7:'device input exhausted'}[i]
        else:
            p.add('FIRST','LDA','OPCODE',3,instruction('LDA',s+9));p.add('','STA','TARGET',3,instruction('STA',s+12));p.add('','J','TARGET',3,instruction('J',s+12));p.add('OPCODE','WORD',-65536,3,word(-65536));p.add('TARGET','RESW',1,3);error='unsupported SIC opcode FF'
        p.end();append('execution fault/limit',p,error=error,limit=100)
    for i in range(10):
        h=f'H^E{i+91:03}  ^000000^000003\n';t='T^000000^03^4C0000\n';e='E^000000\n'
        raw=[h+t, h+t+t+e, h+h+t+e, h+'T^000000^03^GG0000\n'+e,
             h+'T^000000^03^4C00\n'+e, h+'T^000000^1F^'+'00'*31+'\n'+e,
             h+t+'E^000001\n', h+'T^000003^03^4C0000\n'+e,
             'H^E099  ^008000^000003\n'+t+e, h+t+e+t][i]
        # E at byte 1 is loaded, so use a genuinely unloaded entry for the seventh fixture.
        if i==6:raw=h+t+'E^000003\n'
        append('malformed H/T/E loader rejection',raw=raw,error='invalid SIC H/T/E object')
    return cases


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def run_suite(binaries, work):
    backend=Backend(ROOT,binaries,work/'runs')
    assembler,emulator=asm_cases(),emu_cases()
    check(len(assembler)==len(emulator)==100,'case counts')
    check(len({c['source'] for c in assembler})==100,'distinct assembler inputs')
    check(len({c['object'] for c in emulator})==100,'distinct emulator inputs')
    results=[]
    examples=ROOT/'ui/verification'
    for group in ['assembler','emulator']:(examples/group).mkdir(parents=True,exist_ok=True)
    for suite,cases in [('assembler',assembler),('emulator',emulator)]:
        for index,case in enumerate(cases,1):
            if (index-1)%10==0:
                suffix='asm' if suite=='assembler' else 'obj'
                contents=case['source'] if suite=='assembler' else case['object']
                (examples/suite/f'case_{index:03}.{suffix}').write_text(contents,encoding='utf-8')
            detail={'suite':suite,'case':index,'group':case['group'],'expectedError':case['error'],
                    'inputSha256':hashlib.sha256((case['source'] if suite=='assembler' else case['object']).encode()).hexdigest()}
            try:
                if suite=='assembler':
                    job=backend.assemble(case['mode'],case['source'])
                    detail['mode']=case['mode'];detail['exitCodes']=[s['exitCode'] for s in job['stages']]
                    if case['error']:
                        check(not job['success'],'invalid assembly accepted')
                        check(detail['exitCodes'][-1]==1,'expected CLI rejection code 1')
                        check(case['error'] in '\n'.join(job['diagnostics']),f'wrong diagnostic: {job["diagnostics"]}')
                        check(not job['objectCode'],'object left after error')
                    else:
                        check(job['success'],str(job['diagnostics']))
                        expected=case['spec'].expected()
                        directory=backend.runs/job['jobId']
                        for suffix,contents in expected.items():
                            prefix='xe' if case['mode']=='sicxe' else 'p2' if suffix in ('listing.tsv','obj') else 'p1'
                            check((directory/f'{prefix}.{suffix}').read_text()==contents,f'{suffix} mismatch')
                        for name in ('errors','pass1Errors'):check(not backend.artifact(job['jobId'],name).read_bytes(),'unexpected error file')
                        detail['comparedFiles']=len(expected)
                        detail['objectSha256']=hashlib.sha256(job['objectCode'].encode()).hexdigest()
                else:
                    # Seed an independent H/T/E object: emulator expectations do not rely on this assembler.
                    job_id=f'{index:032x}';directory=backend.runs/job_id;directory.mkdir()
                    (directory/'input.obj').write_text(case['object'])
                    (directory/'job.json').write_text(json.dumps({'success':True,'mode':'sic','artifacts':{'object':'input.obj'},'objectHash':hashlib.sha256(case['object'].encode()).hexdigest()}))
                    result=backend.run(job_id,case['limit'],case['stdin']);detail['exitCode']=result['exitCode']
                    if case['error']:
                        check(not result['success'] and result['exitCode']==1,'invalid execution accepted')
                        check(case['error'] in result['diagnostics'],f'wrong diagnostic: {result["diagnostics"]}')
                        check(result['registers'] is None and result['memoryHex'] is None,'stale state after failure')
                    else:
                        check(result['success'],str(result['diagnostics']))
                        detail['expectedRegisters']=case['registers'];detail['actualRegisters']=result['registers']
                        check(result['registers']==case['registers'],'register mismatch')
                        check(result['memoryHex']==case['memory'].hex().upper(),'full 32KiB memory mismatch')
                        check(result['deviceOutput']==case['device'],'device output mismatch')
                        check(result['deviceHex']==case['device'].encode().hex().upper(),'device HEX mismatch')
                        detail['memorySha256']=hashlib.sha256(case['memory']).hexdigest();detail['comparedMemoryBytes']=32768
                detail['passed']=True
            except Exception as exc:
                detail.update(passed=False,failure=str(exc))
                print(f'FAIL {suite} {index}: {exc}',flush=True)
            results.append(detail)
        passed=sum(row['passed'] for row in results if row['suite']==suite)
        print(f'{suite}: {passed}/100',flush=True)
    for suite in ('assembler','emulator'):
        check(len(list((examples/suite).iterdir()))==10,f'{suite}: retained input count must be 10')
    return results


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--bin-dir',type=Path,help='Use prebuilt binaries instead of an isolated native build')
    args=parser.parse_args();stamp=datetime.now(timezone.utc).isoformat()
    with tempfile.TemporaryDirectory(prefix='sic-verify-200-') as tmp:
        work=Path(tmp)
        if args.bin_dir:
            binaries=args.bin_dir.resolve();build_log='Used supplied binaries: '+str(binaries)
        else:
            native=work/'native';native.mkdir();shutil.copy2(ROOT/'Makefile',native);shutil.copytree(ROOT/'src',native/'src')
            process=subprocess.run(['make','CC=cc','CFLAGS=-std=c11 -Wall -Wextra -Wpedantic -Werror -O2','bonus'],cwd=native,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,check=True)
            binaries=native/'build';build_log=process.stdout
        hashes={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in binaries.iterdir() if p.name in ('pass1','pass2','sic-emu','sicxe')}
        rows=run_suite(binaries,work)
        temp_path=str(work)
    check(not Path(temp_path).exists(),'temporary artifacts not removed')
    result={'timestampUTC':stamp,'host':platform.platform(),'scope':'real C CLI + UI Python adapter; no HTTP/browser claims',
            'oracleReview':'Initial XE SUBR fixture arithmetic corrected: 2+3+3+3+4+3+2=20, not 21; production C unchanged.',
            'temporaryArtifactsDeleted':True,'retainedInputsPerSuite':10,'binarySha256':hashes,'buildLog':build_log,'cases':rows}
    output=ROOT/'results/verify_100.json';output.parent.mkdir(exist_ok=True);output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    lines=['# 100회씩 검증 결과','',f'- 실행: {stamp}',f'- 환경: {platform.platform()}',
           '- 범위: 실제 C CLI와 UI Python 어댑터. Docker·HTTP·브라우저 화면 검증은 아님.',
           '- 기대값: 명시한 명령 주소·opcode 상수·산술 계산. 구현 출력에서 기대값을 만들지 않음.',
           '- 에뮬레이터 입력: 어셈블러를 거치지 않고 독립 구성한 H/T/E. 정상 입력은 레지스터·메모리 32KiB 전체·장치 출력 비교.',
           '- 예시 보존: ui/verification/assembler/*.asm 10개, emulator/*.obj 10개. 그룹마다 하나씩 선정.',
           '- 나머지 입력·실행 파일·로그: 임시 디렉터리에서만 생성하고 실행 후 모두 삭제.',
           '- 초기 실행에서 XE 기대값의 SUBR 오프셋을 21로 잘못 더한 것을 발견해 20(2+3+3+3+4+3+2)으로 수정하고 전체 재검증. C 구현 오류는 아님.',
           '- 기존 C 코드, 루트 build/ 및 제출 ZIP은 변경하지 않음.','', '| 구분 | 정상 입력 | 예상 오류 | 통과 | 실패 |','| --- | ---: | ---: | ---: | ---: |']
    for suite in ('assembler','emulator'):
        group=[r for r in rows if r['suite']==suite]
        lines.append(f'| {suite} | {sum(not r["expectedError"] for r in group)} | {sum(bool(r["expectedError"]) for r in group)} | {sum(r["passed"] for r in group)} | {sum(not r["passed"] for r in group)} |')
    lines.extend(['','어셈블러는 기본 SIC 50건과 SIC/XE 50건을 합쳐 100건이다. 에뮬레이터 100건은 기본 SIC 전용이다.','', '## 검증 범주',''])
    counts=Counter((r['suite'],r['group']) for r in rows)
    lines.extend(f'- {suite}: {name} — {count}건' for (suite,name),count in counts.items())
    failed=[r for r in rows if not r['passed']]
    if failed:lines.extend(['','## 실패','']+[f'- {r["suite"]} {r["case"]}: {r["failure"]}' for r in failed])
    lines.extend(['','개별 결과·입력 해시·기대/실제 레지스터: results/verify_100.json.',
                  '재실행: `python3 ui/verify_100.py` (Python 3, C 컴파일러, Make 필요).'])
    report=ROOT/'report/VERIFY_100.md';report.write_text('\n'.join(lines)+'\n')
    print(f'{len(failed)} failures; temporary cases removed; 10 assembler + 10 emulator input files retained.')
    return bool(failed)


if __name__=='__main__':
    raise SystemExit(main())
