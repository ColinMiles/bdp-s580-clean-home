"""Stock-only M07 envelope audit and exact no-change reconstruction.

This module remains a read-only baseline verifier. The separately reviewed
../build.py performs the narrow 0635 insertion and validates its known integrity
fields. The opaque initrd remains unchanged; XOR is not signature validation.
"""
# Why needed: checks the stock update container and supports exact baseline
# reconstruction, giving the build a known reference before filesystem edits.
import functools
import operator
import struct
import zlib

from squashfs31 import ImageError, require, sha

OFFICIAL_BIN_SHA256 = '8a5e4be7dcbe80458b159371274a9d11551e0111c6cb89295aebdb69e220b093'


def substitution(path):
    pairs = [tuple(int(x,16) for x in line.split()) for line in path.read_text().splitlines() if line.strip()]
    require(len(pairs) == 256 and len({a for a,b in pairs}) == 256 and len({b for a,b in pairs}) == 256,
            'substitution must be a byte permutation')
    table = bytes(dict(pairs)[i] for i in range(256))
    inverse = bytes({b:a for a,b in pairs}[i] for i in range(256))
    return table, inverse


def lane_xor(data, n):
    require(n in (4,8), 'only four/eight byte XOR supported')
    padded = data + bytes(-len(data) % n)
    total = functools.reduce(operator.xor, memoryview(padded).cast('I' if n == 4 else 'Q'), 0)
    # Windows/Python runtime used for validation is little endian.
    import sys
    require(sys.byteorder == 'little', 'XOR implementation requires little-endian host')
    return total.to_bytes(n, 'little')


def occurrences(data, pattern):
    pos = 0
    while True:
        pos = data.find(pattern, pos)
        if pos < 0:
            return
        yield pos
        pos += len(pattern)


def audit(encoded, encoded_id, table, inverse):
    require(sha(encoded) == OFFICIAL_BIN_SHA256, 'this audit profile is pinned to the supplied official BIN')
    decoded, ident = encoded.translate(table), encoded_id.translate(table)
    require(decoded[:5] == b'MSB07' and b'M07.R.0631' in decoded[:160], 'wrong model/version profile')
    require(decoded.translate(inverse) == encoded and ident.translate(inverse) == encoded_id, 'substitution roundtrip failed')
    require(len(ident) == 160 and len(decoded) == struct.unpack_from('<I',decoded,0x5c)[0], 'header size mismatch')
    require(ident[:0x54] == decoded[:0x54] and ident[0x5c:] == decoded[0x5c:160], 'ID/header mismatch')
    require(ident[0x54:0x5c] == lane_xor(encoded,8), 'ID eight-byte XOR mismatch')
    outer = []
    for i in range(10):
        offset, size = struct.unpack_from('<II',decoded,0xa0+i*8)
        if size:
            require(offset >= 0xf0 and offset + size <= len(decoded), 'outer entry outside BIN')
            outer.append(dict(index=i,offset=offset,size=size,sha256=sha(decoded[offset:offset+size])))
    main = next(x for x in outer if x['index'] == 8)
    inner = decoded[main['offset']:main['offset']+main['size']]
    target = bytes(x ^ y ^ 255 for x,y in zip(b'XoRS',b'SRoX'))
    require(lane_xor(inner,4) == target, 'inner four-byte XOR mismatch')
    xor_fields = [p+4 for p in occurrences(inner,b'XoRS') if inner[p+8:p+12] == b'SRoX']
    require(len(xor_fields) == 1, 'ambiguous inner checksum field')
    binary_tables = []
    for p in occurrences(inner,struct.pack('<I',0x8530ABCD)*5):
        end = inner.find(struct.pack('<I',0x8530EFEF)*5,p+20)
        require(end > p and (end-p-20) % 20 == 0, 'bad binary table end')
        entries = []
        for at in range(p+20,end,20):
            pid, offset, size, partition_offset, info = struct.unpack_from('<5I',inner,at)
            require(offset+size <= len(inner), 'inner object out of bounds')
            entries.append(dict(pid=pid,offset=offset,size=size,partition_offset=partition_offset,info=info))
        binary_tables.append(dict(offset=p,entries=entries))
    require(bool(binary_tables), 'no binary table')
    tables = []
    for magic, kind in ((0x8530EADC,'partition'),(0x8530AFBE,'component')):
        for p in occurrences(inner,struct.pack('<I',magic)*2):
            _, _, stride, count = struct.unpack_from('<4I',inner,p+8)
            require(stride in (32,64,128) and count <= 1000 and p+stride*(count+1) <= len(inner), 'bad named table')
            records = []
            for i in range(count):
                at = p+stride*(i+1)
                name = inner[at:at+16].split(b'\0')[0].decode('ascii')
                words = struct.unpack_from('<'+'I'*((stride-16)//4),inner,at+16)
                records.append(dict(name=name,words=list(words),record_sha256=sha(inner[at:at+stride])))
            tables.append(dict(kind=kind,offset=p,stride=stride,count=count,records=records))
    uimages = []
    for p in occurrences(inner,b'\x27\x05\x19\x56'):
        if p+64 > len(inner):
            continue
        h = inner[p:p+64]
        size, = struct.unpack_from('>I',h,12)
        if p+64+size > len(inner):
            continue
        hcrc, = struct.unpack_from('>I',h,4)
        dcrc, = struct.unpack_from('>I',h,24)
        require(zlib.crc32(h[:4]+bytes(4)+h[8:]) == hcrc, 'uImage header CRC mismatch')
        require(zlib.crc32(inner[p+64:p+64+size]) == dcrc, 'uImage payload CRC mismatch')
        uimages.append(dict(offset=p,size=size,header_crc32=f'{hcrc:08x}',data_crc32=f'{dcrc:08x}'))
    report = dict(bin_size=len(encoded),bin_sha256=sha(encoded),id_sha256=sha(encoded_id),
                  decode_encode_exact=True,id_xor8_matches=True,inner_xor4_matches=True,
                  inner_xor_field=xor_fields[0],outer=outer,binary_tables=binary_tables,named_tables=tables,
                  uimage_crcs=uimages,all_opaque_fields_preserved=True,
                  cryptographic_authenticity='not established',changed_package_build_allowed=False,
                  blockers=['opaque rootfs_enc_it and component fields not resolved',
                            'update acceptance/recovery and relocation behavior not validated'])
    return decoded, report


def reconstruct_unchanged(encoded, encoded_id, table, inverse, filesystem):
    decoded, report = audit(encoded,encoded_id,table,inverse)
    entries = report['binary_tables'][0]['entries']
    aliases = [x for x in entries if x['pid'] in (17,20)]
    require(len(aliases) == 2 and all(x['size'] == len(filesystem) for x in aliases), 'unexpected normal-rootfs aliases')
    main = next(x for x in report['outer'] if x['index'] == 8)
    output = bytearray(decoded)
    for entry in aliases:
        pos = main['offset'] + entry['offset']
        require(filesystem == decoded[pos:pos+entry['size']],
                'modified package blocked: unresolved nested integrity; use standalone offline SquashFS artifacts')
        output[pos:pos+entry['size']] = filesystem
    rebuilt = bytes(output).translate(inverse)
    require(rebuilt == encoded, 'no-change firmware reconstruction differs')
    # The ID and every known/opaque field remain exactly the original bytes.
    return rebuilt, encoded_id, report

