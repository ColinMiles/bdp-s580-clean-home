"""Replay reviewed ARM ELF32 evidence anchors without executing the target.

This is an evidence verifier, not a decompiler or a whole-program call-graph
proof. Anonymous function boundaries and semantic interpretations are supplied
by the reviewed manifest. Uses only the Python standard library.
"""
# Why needed: replays reviewed static evidence deterministically, so menu
# analysis can check ARM routines without executing firmware code.
import argparse
import hashlib
import json
from pathlib import Path
import struct


class EvidenceError(ValueError):
    pass


def need(condition, message):
    if not condition:
        raise EvidenceError(message)


def integer(value):
    return int(value,0) if isinstance(value,str) else value


class ELF:
    def __init__(self, data):
        self.data = bytes(data)
        need(len(data)>=52 and data[:7]==b'\x7fELF\x01\x01\x01','ELF32 little-endian required')
        h = struct.unpack_from('<HHIIIIIHHHHHH',data,16)
        need(h[0] in (2,3) and h[1]==40 and h[7]==52,'ARM executable/shared-object ELF required')
        need(h[8]==32 and h[10]==40 and h[12]<h[11],'unsupported ELF table layout')
        self.ph = [struct.unpack('<8I',self.read(h[4]+i*32,32)) for i in range(h[9])]
        self.sections = [struct.unpack('<10I',self.read(h[5]+i*40,40)) for i in range(h[11])]
        self.symbols, self.symbol_tables, self.relocations = {}, {}, {}
        for n,s in enumerate(self.sections):
            if s[1] not in (2,11):
                continue
            need(s[9]==16 and s[5]%16==0 and s[6]<len(self.sections),'bad symbol table')
            st = self.sections[s[6]]
            strings = self.read(st[4],st[5])
            table = []
            for off in range(s[4],s[4]+s[5],16):
                name,value,size,info,other,index = struct.unpack('<IIIBBH',self.read(off,16))
                text = self.string_in(strings,name)
                entry = dict(name=text,value=value,size=size,defined=index!=0,type=info&15)
                table.append(entry)
                if text:
                    if text not in self.symbols or entry['defined']:
                        self.symbols[text]=entry
            self.symbol_tables[n]=table
        for s in self.sections:
            if s[1]!=9:
                continue
            need(s[9]==8 and s[5]%8==0 and s[6] in self.symbol_tables,'bad REL table')
            table = self.symbol_tables[s[6]]
            for off in range(s[4],s[4]+s[5],8):
                target,info = struct.unpack('<II',self.read(off,8))
                need(info>>8<len(table),'bad relocation symbol')
                self.relocations[target]=dict(type=info&255,symbol=table[info>>8])

    def read(self, off, size):
        need(0<=off<=len(self.data) and 0<=size<=len(self.data)-off,'ELF file read out of bounds')
        return self.data[off:off+size]

    @staticmethod
    def string_in(data, off):
        need(0<=off<len(data),'string table offset out of bounds')
        end=data.find(b'\0',off)
        need(end>=0,'unterminated ELF string')
        return data[off:end].decode('utf-8')

    def at(self, va, size):
        for p in self.ph:
            if p[0]==1 and p[2]<=va and va+size<=p[2]+p[4]:
                return self.read(p[1]+va-p[2],size)
        raise EvidenceError('address not in initialized PT_LOAD data: '+hex(va))

    def word(self, va):
        return struct.unpack('<I',self.at(va,4))[0]

    def cstring(self, va):
        out=bytearray()
        for i in range(1024):
            value=self.at(va+i,1)[0]
            if not value:
                return out.decode('utf-8')
            out.append(value)
        raise EvidenceError('overlong string')

    def pointer(self, va):
        raw=self.word(va)
        rel=self.relocations.get(va)
        if not rel:
            return raw,None
        typ,symbol=rel['type'],rel['symbol']
        if typ==23: # R_ARM_RELATIVE, runtime load bias intentionally excluded
            return raw,None
        if typ==2 and symbol['defined']: # R_ARM_ABS32
            return (raw+symbol['value'])&0xffffffff,symbol['name']
        if typ in (21,22): # GLOB_DAT/JUMP_SLOT
            return symbol['value'] if symbol['defined'] else None,symbol['name']
        raise EvidenceError('unsupported relocation type '+str(typ))

    @staticmethod
    def immediate(word):
        value,rotate=word&255,((word>>8)&15)*2
        return ((value>>rotate)|(value<<(32-rotate)))&0xffffffff if rotate else value

    def branch(self, va):
        word=self.word(va)
        need(word&0x0e000000==0x0a000000 and word>>28!=15,'not an ARM B/BL instruction')
        displacement=(word&0xffffff)<<2
        if displacement&0x2000000:
            displacement-=0x4000000
        target=(va+8+displacement)&0xffffffff
        return target,bool(word&0x01000000)

    def target_name(self, target):
        direct=[s['name'] for s in self.symbols.values() if s['defined'] and s['value']==target and s['type']==2]
        # ARM three-instruction PLT entry: ADD ip,pc; ADD ip,ip;
        # LDR pc,[ip,#disp]!. Resolve the actual GOT relocation, not ordinal order.
        try:
            a,b,c=[self.word(target+i) for i in (0,4,8)]
            if a&0x0ffff000==0x028fc000 and b&0x0ffff000==0x028cc000 and c&0x0fff0000==0x05bc0000:
                got=(target+8+self.immediate(a)+self.immediate(b)+(c&4095))&0xffffffff
                rel=self.relocations.get(got)
                if rel and rel['type']==22:
                    return rel['symbol']['name']
        except EvidenceError:
            pass
        return direct[0] if direct else None

    def verify(self, claim):
        kind=claim['kind']
        address=integer(claim.get('address',0))
        observed={}
        if kind=='symbol':
            symbol=self.symbols.get(claim['name'])
            need(symbol and symbol['defined'],'symbol missing/undefined')
            need(symbol['value']==address,'symbol address mismatch')
            if 'size' in claim:
                need(symbol['size']==integer(claim['size']),'symbol size mismatch')
            observed=symbol
        elif kind=='bytes':
            expected=bytes.fromhex(claim['hex'])
            need(self.at(address,len(expected))==expected,'instruction/data bytes mismatch')
            observed={'bytes':expected.hex()}
        elif kind=='word':
            value=self.word(address)
            need(value==integer(claim['expected']),'word mismatch')
            observed={'value':hex(value)}
        elif kind=='branch':
            target,link=self.branch(address)
            name=self.target_name(target)
            if 'target' in claim:
                need(target==integer(claim['target']),'branch destination mismatch')
            if 'symbol' in claim:
                need(name==claim['symbol'],'branch symbol/PLT resolution mismatch')
            if 'link' in claim:
                need(link==claim['link'],'B/BL kind mismatch')
            observed=dict(target=hex(target),symbol=name,link=link)
        elif kind=='cstring':
            value=self.cstring(address)
            need(value==claim['expected'],'string mismatch')
            observed={'value':value}
        elif kind=='pic_string':
            pointer=(integer(claim['base'])+self.word(address))&0xffffffff
            value=self.cstring(pointer)
            need(value==claim['expected'],'PIC string mismatch')
            observed={'pointer':hex(pointer),'value':value}
        elif kind=='pointer':
            value,name=self.pointer(address)
            if 'expected' in claim:
                need(value==integer(claim['expected']),'relocated pointer mismatch')
            if 'symbol' in claim:
                need(name==claim['symbol'] or (value is not None and self.target_name(value)==claim['symbol']),
                     'relocated pointer symbol mismatch')
            observed=dict(value=hex(value) if value is not None else None,symbol=name,
                          relocation_type=self.relocations.get(address,{}).get('type'))
        else:
            raise EvidenceError('unrecognized claim kind')
        return dict(id=claim['id'],kind=kind,address=hex(address),result='PASS',observed=observed,
                    interpretation=claim.get('interpretation',''))


def replay(root, manifest):
    results=[]
    for artifact in manifest['artifacts']:
        relative=Path(artifact['path'])
        need(not relative.is_absolute() and '..' not in relative.parts,'artifact path must stay below input root')
        path=(root/relative).resolve()
        need(path.is_relative_to(root.resolve()),'artifact path escaped input root')
        data=path.read_bytes()
        digest=hashlib.sha256(data).hexdigest()
        need(digest==artifact['sha256'],'artifact identity mismatch: '+str(relative))
        elf=ELF(data)
        claims=[elf.verify(c) for c in artifact['claims']]
        results.append(dict(path=relative.as_posix(),sha256=digest,claims=claims))
    return dict(result='PASS',artifacts=results,execution='none',
                scope='reviewed static anchors; no runtime, reachability or performance proof')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('extracted_root',type=Path)
    p.add_argument('manifest',type=Path)
    p.add_argument('new_report',type=Path)
    a=p.parse_args()
    result=replay(a.extracted_root,json.loads(a.manifest.read_text(encoding='utf-8')))
    with a.new_report.open('x',encoding='utf-8') as f:
        json.dump(result,f,indent=2)
        f.write('\n')
    print(json.dumps(dict(result=result['result'],artifacts=len(result['artifacts']),
                          claims=sum(len(x['claims']) for x in result['artifacts']))))


if __name__=='__main__':
    main()

