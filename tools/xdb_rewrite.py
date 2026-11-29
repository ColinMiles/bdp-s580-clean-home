"""Rewrite four reviewed xDb records in the pinned M07.R.0631 database.

The two shipped ARM mutation routines run in a bounded instruction interpreter.
The sole external operation maps a generation-checked node ID to an in-memory
block. Filesystem, transactions, OS calls and device IO are outside that model.
"""
# Why needed: makes the reviewed menu-registration change reproducible while
# constraining mutations to known records and recorded source hashes.
import argparse
import json
import struct
from collections import Counter
from pathlib import Path

from elf_contract import ELF
from menu_plan import Registry, check, lint
from squashfs31 import sha


LIB_HASH = '9aefe5f671c036fc59f6a64f523b3d7e61eaf0f5ca6add912e2a39d463d9c99c'
XDB_HASH = 'fa4282456bf4737a790eac0a927e08fd820f5533a8f60cff777f48275c5a93f5'
TARGETS = ('/system/xMB/plugin/50', '/system/xMB/plugin/53', '/system/xMB/plugin/10', '/system/xMB/category/10')
BLOCK = 0x4000
MASK = 0xffffffff


def node_offset(node):
    return (node >> 16)*BLOCK + (node & 0xffc0)


class MutationMachine:
    """A32 subset for _xDb_Unlink and _xDb_FreeNodeChain, with no host callbacks."""

    DATA = 0x10000000
    INSTANCE = 0x20000000
    STACK = 0x30000000
    UNLINK = 0x1f4378
    FREE = 0x1f0ca0
    RANGES = ((UNLINK, 0x1f4aac), (FREE, 0x1f0de4))

    def __init__(self, data, elf):
        self.data = bytearray(data)
        self.code = {address: elf.word(address) for start, end in self.RANGES for address in range(start,end,4)}
        self.state = bytearray(0x100)
        # xDb_Open initializes the allocator threshold at instance+0x48.
        struct.pack_into('<I', self.state, 0x48, 0x3f)
        self.stack = bytearray(0x2000)
        self.steps = 0

    def memory(self, address, size):
        for base, data in ((self.DATA,self.data),(self.INSTANCE,self.state),(self.STACK,self.stack)):
            if base <= address and address + size <= base + len(data):
                return data,address-base
        raise ValueError(f'address outside interpreter memory: {address:#x}')

    def read(self, address, size=4):
        data,offset = self.memory(address,size)
        return int.from_bytes(data[offset:offset+size], 'little')

    def write(self, address, value, size=4):
        data,offset = self.memory(address,size)
        data[offset:offset+size] = (value & ((1 << (8*size))-1)).to_bytes(size,'little')

    def rw_node(self, node):
        offset = node_offset(node)
        check(node > 0 and offset <= len(self.data)-64, 'ARM mutation requested an unmapped node')
        check(self.data[offset+4] == node & 255, 'ARM mutation requested a stale node ID')
        return self.DATA + offset

    @staticmethod
    def shift(value, operand, carry):
        amount, kind = (operand >> 7)&31, (operand >> 5)&3
        check(not operand & 16, 'unsupported register shift')
        if kind == 0:
            return (value << amount)&MASK, bool(value & (1 << (32-amount))) if amount else carry
        if kind == 1:
            amount = amount or 32
            return value >> amount, bool(value & (1 << (amount-1)))
        if kind == 2:
            amount = amount or 32
            signed = value if value < 0x80000000 else value-(1 << 32)
            return (signed >> amount)&MASK, bool(value & (1 << (amount-1)))
        if not amount:
            return (int(carry)<<31)|(value>>1), bool(value&1)
        return ((value>>amount)|(value<<(32-amount)))&MASK, bool(value & (1 << (amount-1)))

    def run(self, address, node, flag):
        regs = [0]*16
        regs[:3] = [self.INSTANCE,node,flag]
        regs[13] = self.STACK + len(self.stack)
        regs[15] = address
        n=z=c=v=False
        start = self.steps
        while regs[15]:
            pc = regs[15]
            self.steps += 1
            check(self.steps-start < 20000 and pc in self.code, f'invalid ARM interpreter control flow at {pc:#x}')
            word = self.code[pc]
            regs[15] = pc+4
            cond = word>>28
            check(cond!=15, f'unsupported unconditional ARM extension at {pc:#x}')
            conditions = (z,not z,c,not c,n,not n,v,not v,c and not z,not c or z,n==v,n!=v,not z and n==v,z or n!=v,True,False)
            if not conditions[cond]:
                continue
            rn,rd = (word>>16)&15,(word>>12)&15
            base = regs[rn] if rn != 15 else pc+8
            group = (word>>25)&7
            if group == 5:
                delta = (word&0xffffff)<<2
                if delta&0x2000000:
                    delta -= 0x4000000
                target = pc+8+delta
                if word&(1<<24):
                    regs[14] = pc+4
                if target == 0x13af4c:
                    regs[0] = self.rw_node(regs[1])
                else:
                    regs[15] = self.UNLINK if target==0x13ce18 else target
                continue
            if group == 4:
                kind = (word >> 16)&0xfff
                register_list = [i for i in range(16) if word&(1<<i)]
                check(kind in (0x92d,0x8bd), f'unsupported multiple transfer at {pc:#x}')
                if kind == 0x92d:
                    regs[13] -= len(register_list)*4
                    for i,reg in enumerate(register_list):
                        self.write(regs[13]+i*4, regs[reg])
                else:
                    stack = regs[13]
                    for i,reg in enumerate(register_list):
                        regs[reg] = self.read(stack+i*4)
                    regs[13] = stack+len(register_list)*4
                continue
            if group in (2,3):
                check(word&(1<<24) and not word&(1<<21), f'unsupported address writeback at {pc:#x}')
                offset = self.shift(regs[word&15],word,c)[0] if group==3 else word&4095
                addr = base+offset if word&(1<<23) else base-offset
                size = 1 if word&(1<<22) else 4
                if word&(1<<20):
                    regs[rd] = self.code[addr] if rn==15 and size==4 else self.read(addr,size)
                else:
                    self.write(addr,regs[rd],size)
                continue
            check(group in (0,1), f'unsupported ARM instruction at {pc:#x}')
            opcode = (word>>21)&15
            if group == 1:
                operand = ELF.immediate(word)
                carry = bool(operand>>31) if word&0xf00 else c
            else:
                operand,carry = self.shift(regs[word&15],word,c)
            a,b = base,operand
            if opcode in (2,3,10,4):
                if opcode == 3:
                    a,b = b,a
                subtract = opcode != 4
                full = a-b if subtract else a+b
                result = full&MASK
                carry = a>=b if subtract else full>MASK
                overflow = bool(((a^b) if subtract else ~(a^b)) & (a^result) & (1<<31))
            else:
                logical = {0:a&b,1:a^b,8:a&b,12:a|b,13:b,14:a&~b,15:~b}
                check(opcode in logical, f'unsupported ALU instruction at {pc:#x}')
                result,overflow = logical[opcode]&MASK,v
            if word&(1<<20):
                n,z,c,v = bool(result>>31), result==0,carry,overflow
            if opcode not in (8,10):
                regs[rd] = result
        check(regs[13]==self.STACK+len(self.stack), 'unbalanced ARM interpreter stack')
        check(regs[0]<0x80000000, f'xDb mutation returned signed error {regs[0]-2**32}')
        return regs[0]


def inventory(data):
    """Check sibling-tree order, RB color/height, counts, and allocator lists."""
    db = Registry(data)
    used = set()
    values = set()
    counts = Counter()
    extension_blocks = Counter()

    def claim(node):
        offset = db.location(node)
        check(offset % BLOCK >= 64 and offset not in used, 'duplicate or header node in active tree')
        used.add(offset)
        return offset

    def fold(name):
        return name.encode('utf-8').lower()

    def tree(node, owner, parent, side, lo=None, hi=None, parent_red=False, attribute=False):
        if not node:
            return 0,1
        pos = claim(node)
        flags = data[pos+5]
        red = bool(flags&4)
        check(flags&3==side and db.u32(pos+0xc)==parent and db.u32(pos+0x20)==owner, 'bad physical parent/slot')
        check(not red or (side>=2 and not parent_red), 'invalid red node')
        check(bool(flags&0x80)==attribute, 'unexpected key/attribute flags')
        name = fold(db.text(node))
        # Sony also supports sorted chains with alternative comparison rules.
        # Compare name order separately for the two affected xMB trees below.
        if lo is not None or hi is not None:
            check((lo is None or lo<name) and (hi is None or name<hi), 'sibling order violation')
        extension = db.u32(pos)
        while extension:
            at = claim(extension)
            counts['extensions'] += 1
            extension_blocks[at//BLOCK] += 1
            extension = db.u32(at)
        compare = owner in (0x3320,0x3420) and not attribute
        left,lh = tree(db.u32(pos+0x18),owner,node,2,lo,name if compare else None,red,attribute)
        right,rh = tree(db.u32(pos+0x1c),owner,node,3,name if compare else None,hi,red,attribute)
        check(lh==rh and db.u32(pos+8)==left+right, f'RB height/count mismatch at {node:#x}')
        if attribute:
            values.add(node)
        else:
            check(node==0x40 or node in db.seen, 'active key omitted by logical reader')
            tree(db.u32(pos+0x10),node,node,0)
            tree(db.u32(pos+0x14),node,node,1,attribute=True)
        return left+right+1,lh+int(not red)

    # The synthetic root is not itself a regular tree node.
    used.add(0x40)
    check(db.u32(0x50)==0xa0, 'unexpected root link')
    tree(0xa0,0x40,0x40,0)
    free = set()
    headers = []
    for i in range(len(data)//BLOCK):
        start = i*BLOCK
        check(data[start+4:start+8]==b' xDb' and db.u32(start+0x10)==i, 'block identity mismatch')
        node,count = db.u32(start),db.u32(start+0xc)
        check(count <= 255,'impossible free count')
        for _ in range(count):
            at = db.location(node)
            check(at//BLOCK==i and at % BLOCK >= 64 and at not in free and at not in used,
                  'invalid allocator free chain')
            free.add(at)
            node=db.u32(at)
        header_count = db.u32(start+0x24)
        active_slots = sum(x//BLOCK==i for x in used)
        check(active_slots+count==255, 'unaccounted slots in allocator block')
        check(header_count==active_slots-extension_blocks[i]-int(i==0), 'allocator primary count mismatch')
        headers.append(dict(block=i,free=count,primary_allocations=header_count,active_slots=active_slots))
    check(len(used)+len(free)==len(data)//64-len(headers), 'unaccounted physical slots')
    return db, dict(blocks=headers, key_count=len(db.records), value_count=len(values),
                    extension_count=counts['extensions'], free_slots=len(free))


def rewrite(data, library, proposal):
    check(sha(data)==XDB_HASH and sha(library)==LIB_HASH, 'input is not the pinned M07.R.0631 artifact pair')
    plan = lint(data,proposal)
    check(set(plan['omitted_paths'])==set(TARGETS), 'writer supports the reviewed four-record omission only')
    before, before_inventory = inventory(data)
    baseline = {row['path']:row for row in before.records}
    elf = ELF(library)
    check(elf.symbols['_xDb_Unlink']['value']==MutationMachine.UNLINK and
          elf.symbols['_xDb_FreeNodeChain']['value']==MutationMachine.FREE, 'mutation symbol mismatch')
    # The older disassembler did not label this PLT entry. Verify its actual
    # GOT relocation before substituting a cache-only node address lookup.
    check(elf.target_name(0x13af4c)=='_xDb_GetNodeReadWrite', 'write accessor PLT target mismatch')
    machine = MutationMachine(data,elf)
    operations = []
    for path in TARGETS:
        row = baseline[path]
        key,value = int(row['node_id'],0),int(row['value_node_id'],0)
        offset = before.location(key)
        check(not before.u32(offset+0x10), 'refusing to erase key with children')
        # xDb_Delete descends into attributes before unlinking/freeing the key.
        for node in (value,key):
            machine.run(machine.UNLINK,node,1)
            machine.run(machine.FREE,node,1)
        operations.append(dict(path=path,key_id=hex(key),value_id=hex(value)))
    candidate = bytes(machine.data)
    after, after_inventory = inventory(candidate)
    expected = {p:r for p,r in baseline.items() if p not in TARGETS}
    actual = {r['path']:r for r in after.records}
    # Red-black rotations legitimately change the retained nodes' link flags.
    def semantic(records):
        return {p:{k:v for k,v in row.items() if k!='type_byte'} for p,row in records.items()}
    check(semantic(actual)==semantic(expected), 'unexpected retained-node change')
    remaining = lint(candidate,{'omit_registrations':[]})
    check(remaining['expected_ready_before']==plan['expected_ready_after']==13, 'rewritten registry count mismatch')
    changed = [i for i,(left,right) in enumerate(zip(data,candidate)) if left!=right]
    report = dict(status='OFFLINE_XDB_REWRITE_VALIDATED', input_sha256=sha(data), output_sha256=sha(candidate),
                  libx2_sha256=sha(library), bytes=len(candidate), operations=operations,
                  before=before_inventory, after=after_inventory,
                  expected_ready_before=plan['expected_ready_before'], expected_ready_after=13,
                  changed_bytes=len(changed), changed_blocks=sorted({i//BLOCK for i in changed}),
                  arm_instructions_interpreted=machine.steps, standalone_xdb=True, player_tested=False)
    return candidate,report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('xdb',type=Path)
    parser.add_argument('libx2',type=Path)
    parser.add_argument('proposal',type=Path)
    parser.add_argument('new_xdb',type=Path)
    parser.add_argument('new_report',type=Path)
    args = parser.parse_args()
    check(args.new_xdb.resolve()!=args.new_report.resolve(), 'output paths must differ')
    check(not args.new_xdb.exists() and not args.new_report.exists(), 'output paths must be new')
    result,report = rewrite(args.xdb.read_bytes(),args.libx2.read_bytes(),json.loads(args.proposal.read_text(encoding='utf-8')))
    with args.new_xdb.open('xb') as target:
        target.write(result)
    with args.new_report.open('x',encoding='utf-8') as target:
        json.dump(report,target,indent=2)
        target.write('\n')
    print(json.dumps(report,indent=2))


if __name__=='__main__':
    main()

