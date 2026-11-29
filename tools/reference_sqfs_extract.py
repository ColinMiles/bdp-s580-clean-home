"""Read-only SquashFS 3.x inspection. File-format interpretation follows
plougher/squashfs-tools squashfs_compat.h and unsquash-3.c.
No image code is executed; only directories and regular files are materialized.
"""
# Why needed: supplies an independent read-only extraction for comparison with
# the primary parser, reducing the chance that one parser validates itself.
import collections, functools, hashlib, json, pathlib, struct, zlib

BASE = pathlib.Path(__file__).resolve().parent
SOURCE = BASE / 'part_17_rootfs_normal.bin'
DEST = BASE / 'rootfs-extracted'
raw = SOURCE.read_bytes()
fields = struct.unpack_from('<7I4H3BIQ3I7Q', raw)
magic, inode_count = fields[:2]
assert magic == 0x73717368 and fields[7:9] == (3, 1)
flags, root, block_size, fragment_count = fields[11], fields[15], fields[16], fields[17]
used, uid_start, gid_start, itable, dtable, ftable, lookup = fields[19:]
assert 0 < used <= len(raw)
data = raw[:used]
errors = []

def read(offset, size):
    assert 0 <= offset <= len(data) and 0 <= size <= len(data) - offset, (offset, size)
    return data[offset:offset+size]

@functools.lru_cache(maxsize=None)
def metadata(pos):
    h, = struct.unpack('<H', read(pos, 2))
    start = pos + 2 + (1 if flags & 4 else 0)
    size = h & 0x7fff
    content = read(start, size)
    if not h & 0x8000:
        content = zlib.decompress(content)
    assert len(content) <= 8192
    return content, start + size

def meta_read(pos, offset, size):
    out = bytearray()
    while size:
        chunk, nxt = metadata(pos)
        assert offset <= len(chunk), (pos, offset, len(chunk))
        count = min(size, len(chunk)-offset)
        out.extend(chunk[offset:offset+count])
        size -= count
        offset += count
        if size:
            pos, offset = nxt, 0
    return bytes(out)

def bits(buf, start, count):
    value = int.from_bytes(buf[start//8:(start+count+7)//8], 'little')
    return (value >> (start % 8)) & ((1 << count)-1)

fragment_indexes = struct.unpack('<'+'Q'*((fragment_count*16+8191)//8192),
    read(ftable, ((fragment_count*16+8191)//8192)*8))
fragment_bytes = b''.join(metadata(p)[0] for p in fragment_indexes)
fragments = [struct.unpack_from('<QII', fragment_bytes, n*16) for n in range(fragment_count)]

@functools.lru_cache(maxsize=256)
def data_block(pos, encoded_size):
    size = encoded_size & 0xffffff
    chunk = read(pos, size)
    if not encoded_size & 0x1000000:
        chunk = zlib.decompress(chunk)
    assert len(chunk) <= block_size
    return chunk

def inode(ref):
    p, off = itable + (ref >> 16), ref & 0xffff
    b = meta_read(p, off, 12)
    typ = bits(b, 0, 4)
    info = dict(type=typ, mode=oct(bits(b,4,12)), uid_index=bits(b,16,8),
        gid_index=bits(b,24,8), mtime=bits(b,32,32), inode_number=bits(b,64,32), inode_ref=ref)
    assert 1 <= info['inode_number'] <= inode_count
    if typ in (1, 8):
        b = meta_read(p,off,28 if typ==1 else 31)
        if typ==1:
            info.update(size=bits(b,128,19), offset=bits(b,147,13), start=bits(b,160,32))
        else:
            info.update(size=bits(b,128,27), offset=bits(b,155,13), start=bits(b,168,32))
    elif typ in (2,9):
        hsize=32 if typ==2 else 40
        b=meta_read(p,off,hsize)
        shift=0 if typ==2 else 32
        info.update(start=bits(b,96+shift,64), fragment=bits(b,160+shift,32),
                    offset=bits(b,192+shift,32), size=bits(b,224+shift,32 if typ==2 else 64))
        count=info['size']//block_size
        if info['fragment']==0xffffffff and info['size']%block_size:
            count += 1
        bb=meta_read(p,off,hsize+count*4)[hsize:]
        info['block_sizes']=list(struct.unpack('<'+'I'*count,bb))
    elif typ==3:
        b=meta_read(p,off,18)
        size=bits(b,128,16)
        info['target']=meta_read(p,off,18+size)[18:].decode('utf-8','surrogateescape')
    return info

def file_bytes(info):
    out=bytearray()
    pos=info['start']
    for size in info['block_sizes']:
        want=min(block_size,info['size']-len(out))
        block=data_block(pos,size) if size else bytes(want)
        assert len(block)==want, (len(block),want)
        out.extend(block)
        pos+=size&0xffffff
    if len(out)<info['size']:
        assert info['fragment'] < len(fragments)
        pos,size,_=fragments[info['fragment']]
        fragment=data_block(pos,size)
        want=info['size']-len(out)
        piece=fragment[info['offset']:info['offset']+want]
        assert len(piece)==want
        out.extend(piece)
    assert len(out)==info['size']
    return bytes(out)

def entries(info):
    size=info['size']-3
    assert 0 <= size <= 8*1024*1024
    b=meta_read(dtable+info['start'],info['offset'],size)
    cursor=0
    result=[]
    while cursor<len(b):
        count,start,ino=struct.unpack_from('<BII',b,cursor)
        cursor+=9
        for _ in range(count+1):
            entry=b[cursor:cursor+5]
            assert len(entry)==5
            offset=bits(entry,0,13)
            typ=bits(entry,13,3)
            length=bits(entry,16,8)+1
            cursor+=5
            name=b[cursor:cursor+length].decode('utf-8','surrogateescape')
            assert len(b[cursor:cursor+length])==length
            cursor+=length
            assert name not in ('','.','..') and '/' not in name and '\\' not in name and ':' not in name
            result.append((name,(start<<16)|offset,typ))
    assert cursor==len(b)
    return result

inventory=[]
visited_dirs=set()
DEST.mkdir(exist_ok=True)
def walk(path, ref):
    info=inode(ref)
    info['path']=path
    inventory.append(info)
    dest=DEST.joinpath(*path.split('/')) if path else DEST
    assert dest.resolve().is_relative_to(DEST.resolve())
    if info['type'] in (1,8):
        assert ref not in visited_dirs
        visited_dirs.add(ref)
        dest.mkdir(exist_ok=True)
        for name,childref,typ in entries(info):
            walk(path+'/'+name if path else name,childref)
    elif info['type'] in (2,9):
        try:
            content=file_bytes(info)
            info['sha256']=hashlib.sha256(content).hexdigest()
            dest.write_bytes(content)
            info['extracted']=True
        except Exception as exc:
            info['extracted']=False
            info['error']=repr(exc)
            errors.append(dict(path=path,error=repr(exc)))
    # Symlinks, device nodes and IPC objects remain metadata only.

try:
    walk('',root)
except Exception as exc:
    errors.append(dict(stage='walk',error=repr(exc)))
    raise
finally:
    report=dict(source=str(SOURCE), source_sha256=hashlib.sha256(raw).hexdigest(),
       filesystem_sha256=hashlib.sha256(data).hexdigest(), filesystem_bytes=used,
       trailing_bytes=len(raw)-used, superblock=list(fields),
       entry_count=len(inventory), unique_inodes=len({x['inode_number'] for x in inventory}),
       type_counts=dict(collections.Counter(x['type'] for x in inventory)), errors=errors,
       entries=inventory)
    (BASE/'sqfs_inventory.json').write_text(json.dumps(report,indent=2,ensure_ascii=True),encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k not in ('entries','superblock')},indent=2))

