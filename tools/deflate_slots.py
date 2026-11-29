"""Exact-size RFC1950/1951 streams using real empty DEFLATE blocks.

No bytes are appended after Adler32. Empty blocks are inside the stream and
consume the entire fixed slot. A rejected fit never changes the image.
"""
# Why needed: changed compressed files must fit their original SquashFS slots;
# this module checks exact-size streams before the partition is rebuilt.
import struct
import zlib


class FitError(ValueError):
    pass


def inflate(data, limit):
    d = zlib.decompressobj()
    try:
        plain = d.decompress(data, limit + 1)
    except zlib.error as exc:
        raise FitError(f'invalid zlib stream: {exc}') from exc
    if len(plain) > limit or not d.eof or d.unused_data or d.unconsumed_tail:
        raise FitError('oversized, truncated, or trailing zlib stream')
    return plain


class Bits:
    def __init__(self, data):
        self.data, self.pos = data, 0

    def read(self, n):
        if self.pos + n > len(self.data) * 8:
            raise FitError('truncated DEFLATE bits')
        start = self.pos
        self.pos += n
        v = int.from_bytes(self.data[start // 8:(self.pos + 7) // 8], 'little')
        return (v >> (start % 8)) & ((1 << n) - 1)


def huffman(lengths):
    counts = [0] * 16
    for n in lengths:
        if not 0 <= n <= 15:
            raise FitError('bad Huffman length')
        if n:
            counts[n] += 1
    codes, code = {}, 0
    next_code = [0] * 16
    for n in range(1, 16):
        code = (code + counts[n - 1]) << 1
        next_code[n] = code
        if code + counts[n] > 1 << n:
            raise FitError('oversubscribed Huffman tree')
    for symbol, n in enumerate(lengths):
        if n:
            c = next_code[n]
            next_code[n] += 1
            rev = int(f'{c:0{n}b}'[::-1], 2)
            codes[(n, rev)] = symbol
    short = [None] * 512
    for (n,rev), s in codes.items():
        if n <= 9:
            item = s,n
            for prefix in range(rev,512,1 << n):
                short[prefix] = item
    return short,codes,max(lengths,default=0)


def symbol(bits, codes):
    short,lookup,maximum = codes
    available = len(bits.data) * 8 - bits.pos
    value = int.from_bytes(bits.data[bits.pos // 8:bits.pos // 8 + 3], 'little') >> (bits.pos % 8)
    item = short[value & 511]
    if item:
        s,n = item
        if n > available:
            raise FitError('truncated Huffman code')
        bits.pos += n
        return s
    for n in range(10,min(maximum,available)+1):
        key = n,value & ((1 << n) - 1)
        if key in lookup:
            bits.pos += n
            return lookup[key]
    raise FitError('invalid Huffman code')


LENGTH_BASE = [3,4,5,6,7,8,9,10,11,13,15,17,19,23,27,31,35,43,51,59,67,83,99,115,131,163,195,227,258]
LENGTH_EXTRA = [0,0,0,0,0,0,0,0,1,1,1,1,2,2,2,2,3,3,3,3,4,4,4,4,5,5,5,5,0]
DIST_BASE = [1,2,3,4,5,7,9,13,17,25,33,49,65,97,129,193,257,385,513,769,1025,1537,2049,3073,4097,6145,8193,12289,16385,24577]
DIST_EXTRA = [0,0,0,0,1,1,2,2,3,3,4,4,5,5,6,6,7,7,8,8,9,9,10,10,11,11,12,12,13,13]
FIXED_LIT = huffman([8]*144 + [9]*112 + [7]*24 + [8]*8)
FIXED_DIST = huffman([5]*32)


def deflate_end(raw, limit):
    """Independently walk blocks; return final-header bit, end bit, output size."""
    b, produced = Bits(raw), 0
    while True:
        final_at = b.pos
        final, kind = b.read(1), b.read(2)
        if kind == 0:
            b.read(-b.pos % 8)
            n, inv = b.read(16), b.read(16)
            if n ^ inv != 0xffff:
                raise FitError('bad stored block length')
            if b.pos + n * 8 > len(raw) * 8:
                raise FitError('truncated stored block')
            b.pos += n * 8
            produced += n
        elif kind in (1, 2):
            lit, dist = FIXED_LIT, FIXED_DIST
            if kind == 2:
                nl, nd, nc = b.read(5) + 257, b.read(5) + 1, b.read(4) + 4
                if nl > 286:
                    raise FitError('bad literal alphabet')
                # RFC1951 code-length permutation (explicit to avoid inference).
                order = [16,17,18,0,8,7,9,6,10,5,11,4,12,3,13,2,14,1,15]
                cl = [0] * 19
                for i in range(nc):
                    cl[order[i]] = b.read(3)
                tree = huffman(cl)
                lengths = []
                while len(lengths) < nl + nd:
                    s = symbol(b, tree)
                    if s <= 15:
                        lengths.append(s)
                    elif s == 16:
                        if not lengths:
                            raise FitError('repeat without predecessor')
                        lengths.extend([lengths[-1]] * (b.read(2) + 3))
                    else:
                        lengths.extend([0] * (b.read(3 if s == 17 else 7) + (3 if s == 17 else 11)))
                if len(lengths) != nl + nd or not lengths[256]:
                    raise FitError('bad dynamic lengths')
                lit, dist = huffman(lengths[:nl]), huffman(lengths[nl:])
            while True:
                s = symbol(b, lit)
                if s < 256:
                    produced += 1
                elif s == 256:
                    break
                elif s <= 285:
                    i = s - 257
                    n = LENGTH_BASE[i] + b.read(LENGTH_EXTRA[i])
                    d = symbol(b, dist)
                    if d >= 30:
                        raise FitError('invalid distance code')
                    distance = DIST_BASE[d] + b.read(DIST_EXTRA[d])
                    if distance > min(produced, 32768):
                        raise FitError('invalid backward distance')
                    produced += n
                else:
                    raise FitError('invalid length code')
                if produced > limit:
                    raise FitError('DEFLATE output exceeds limit')
        else:
            raise FitError('reserved DEFLATE block')
        if produced > limit:
            raise FitError('DEFLATE output exceeds limit')
        if final:
            if (b.pos + 7) // 8 != len(raw):
                raise FitError('trailing raw DEFLATE bytes')
            return final_at, b.pos, produced


class Writer:
    def __init__(self, data, end):
        self.data = bytearray(data[:(end + 7) // 8])
        self.pos = end
        if end % 8:
            self.data[-1] &= (1 << (end % 8)) - 1

    def write(self, value, n):
        for i in range(n):
            if self.pos // 8 == len(self.data):
                self.data.append(0)
            self.data[self.pos // 8] |= ((value >> i) & 1) << (self.pos % 8)
            self.pos += 1

    def fixed(self, final):
        self.write(int(final) | 2, 3)
        self.write(0, 7)  # fixed-Huffman end-of-block 256

    def stored(self, final):
        self.write(int(final), 3)
        self.write(0, -self.pos % 8)
        self.write(0, 16)
        self.write(0xffff, 16)


def pad_stream(stream, size, plain_size):
    if len(stream) == size:
        return stream
    if len(stream) > size or size < 8:
        raise FitError('compressed data does not fit fixed slot')
    raw = stream[2:-4]
    final_at, end, produced = deflate_end(raw, plain_size)
    if produced != plain_size:
        raise FitError('DEFLATE size mismatch')
    target = size - 6
    choice = None
    for n in range(16):
        prefix = end + n * 10
        for stored_final in (False, True):
            final_bits = ((prefix + 3 + 7) // 8) * 8 + 32 if stored_final else prefix + 10
            if (final_bits + 7) // 8 == target:
                choice = n, 0, stored_final
                break
            # First nonfinal stored block aligns the stream. Each further one
            # adds exactly five bytes, so large slots need no search loop.
            p = ((prefix + 3 + 7) // 8) * 8 + 32
            minimum = (p + (40 if stored_final else 10) + 7) // 8
            if target >= minimum and (target - minimum) % 5 == 0:
                choice = n, 1 + (target - minimum) // 5, stored_final
                break
        if choice:
            break
    if not choice:
        raise FitError('cannot encode this exact compressed slot length')
    w = Writer(raw, end)
    w.data[final_at // 8] &= ~(1 << (final_at % 8))
    n, k, stored_final = choice
    for _ in range(n):
        w.fixed(False)
    for _ in range(k):
        w.stored(False)
    (w.stored if stored_final else w.fixed)(True)
    result = stream[:2] + bytes(w.data) + stream[-4:]
    if len(result) != size:
        raise FitError('internal fixed-slot length error')
    return result


def compress_exact(plain, size):
    """Fail closed if a valid whole stream cannot occupy exactly size bytes."""
    best = None
    for strategy in (zlib.Z_DEFAULT_STRATEGY, zlib.Z_FILTERED, zlib.Z_FIXED):
        for mem_level in (8, 6, 5, 9, 7, 4, 3, 2, 1):
            for level in (9, 8, 7, 6, 5, 4, 3, 2, 1):
                c = zlib.compressobj(level, zlib.DEFLATED, 15, mem_level, strategy)
                stream = c.compress(plain) + c.flush()
                best = len(stream) if best is None else min(best, len(stream))
                try:
                    result = pad_stream(stream, size, len(plain))
                except FitError:
                    continue
                if inflate(result, len(plain)) != plain:
                    raise FitError('exact compression verification failed')
                deflate_end(result[2:-4], len(plain))
                return result
    raise FitError(f'no exact compressed fit: slot={size}, smallest tried={best}')

