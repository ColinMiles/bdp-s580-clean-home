"""Little-endian SquashFS 3.1 reader and fixed-layout replacement builder.

The writer intentionally keeps the original superblock, inode/directory/fragment
and lookup tables, all file sizes and every compressed slot length unchanged.
It never materializes symlinks or runs files from the image.
"""
# Why needed: reads the device's legacy SquashFS variant and rebuilds fixed-size
# file slots without shifting partition data or changing image layout.
from collections import Counter, OrderedDict
import hashlib
import struct

from deflate_slots import compress_exact, inflate


class ImageError(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise ImageError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def inflate_sony(data, limit):
    """Observed Sony profile: zlib stream + LE32 uncompressed-length trailer."""
    require(len(data) >= 10, 'truncated Sony compressed slot')
    expected, = struct.unpack('<I', data[-4:])
    require(expected <= limit, 'Sony length trailer exceeds block limit')
    plain = inflate(data[:-4], limit)
    require(len(plain) == expected, 'Sony uncompressed-length trailer mismatch')
    return plain


def bits(data, start, n):
    return (int.from_bytes(data[start // 8:(start + n + 7) // 8], 'little') >> (start % 8)) & ((1 << n) - 1)


class Image:
    def __init__(self, raw):
        self.raw = bytes(raw)
        require(len(raw) >= 119, 'truncated superblock')
        self.super = struct.unpack_from('<7I4H3BIQ3I7Q', raw)
        f = self.super
        require(f[0] == 0x73717368 and f[7:9] == (3, 1), 'only little-endian SquashFS 3.1 supported')
        self.count, self.flags, self.root, self.block_size, self.fragment_count = f[1], f[11], f[15], f[16], f[17]
        self.used, self.uid_start, self.gid_start, self.itable, self.dtable, self.ftable, self.lookup = f[19:]
        require(self.block_size in (4096,8192,16384,32768,65536,131072,262144,524288,1048576), 'unsupported block size')
        require(self.block_size == 1 << f[10], 'block log mismatch')
        require(119 <= self.used <= len(raw), 'invalid bytes_used')
        require(119 <= self.itable <= self.dtable < self.used, 'bad table ordering')
        require(0 < self.count <= 1000000 and self.fragment_count <= 1000000, 'excessive counts')
        require(not self.flags & 4, 'metadata check-byte variant not supported by writer')
        self.metadata_spans = {}
        self._metadata_cache = {}
        self._data_cache = OrderedDict()
        self.fragments = []
        for entry in self.indexed_table(self.ftable, self.fragment_count * 16):
            self.fragments.append(struct.unpack('<QII', entry))
        self.entries = {}
        self._walk('', self.root, set(), set())
        require(len({i['inode_number'] for i in self.entries.values()}) == self.count,
                'reachable inode count does not match superblock')
        self.uids = struct.unpack('<' + 'I' * f[12], self.read(self.uid_start, f[12] * 4))
        self.gids = struct.unpack('<' + 'I' * f[13], self.read(self.gid_start, f[13] * 4)) if f[13] else ()
        for i in self.entries.values():
            require(i['uid_index'] < len(self.uids), 'bad UID index')
            require(i['gid_index'] == 255 or i['gid_index'] < len(self.gids), 'bad GID index')
        if self.flags & 128:
            refs = [struct.unpack('<Q', v)[0] for v in self.indexed_table(self.lookup, self.count * 8, 8)]
            for info in self.entries.values():
                require(refs[info['inode_number'] - 1] == info['inode_ref'], 'export lookup inode mismatch')
        self._validate_extents()

    def read(self, offset, size):
        require(0 <= offset <= self.used and 0 <= size <= self.used - offset, 'read outside filesystem')
        return self.raw[offset:offset + size]

    def metadata(self, pos):
        if pos in self._metadata_cache:
            return self._metadata_cache[pos]
        h, = struct.unpack('<H', self.read(pos, 2))
        size = h & 0x7fff
        require(0 < size <= 8192, 'invalid metadata slot size')
        encoded = self.read(pos + 2, size)
        plain = encoded if h & 0x8000 else inflate_sony(encoded, 8192)
        require(0 < len(plain) <= 8192, 'invalid metadata output size')
        self.metadata_spans[pos] = pos + 2 + size
        result = plain, pos + 2 + size
        self._metadata_cache[pos] = result
        return result

    def meta_read(self, pos, offset, size):
        out = bytearray()
        while size:
            block, nxt = self.metadata(pos)
            require(0 <= offset < len(block), 'bad metadata reference')
            n = min(size, len(block) - offset)
            out.extend(block[offset:offset + n])
            size -= n
            pos, offset = nxt, 0
        return bytes(out)

    def indexed_table(self, pos, total, stride=16):
        if not total:
            return []
        n = (total + 8191) // 8192
        indexes = struct.unpack('<' + 'Q' * n, self.read(pos, n * 8))
        out = b''
        for i, p in enumerate(indexes):
            block, _ = self.metadata(p)
            require(len(block) == min(8192, total - i * 8192), 'indexed metadata length mismatch')
            out += block
        return [out[i:i + stride] for i in range(0, total, stride)]

    def inode(self, ref):
        pos, off = self.itable + (ref >> 16), ref & 0xffff
        require(self.itable <= pos < self.dtable and off < 8192, 'bad inode reference')
        b = self.meta_read(pos, off, 12)
        typ = bits(b, 0, 4)
        info = dict(type=typ, mode=bits(b,4,12), uid_index=bits(b,16,8), gid_index=bits(b,24,8),
                    mtime=bits(b,32,32), inode_number=bits(b,64,32), inode_ref=ref)
        require(1 <= info['inode_number'] <= self.count, 'invalid inode number')
        if typ in (1, 8):
            b = self.meta_read(pos, off, 28 if typ == 1 else 31)
            info.update(nlink=bits(b,96,32))
            if typ == 1:
                info.update(size=bits(b,128,19), offset=bits(b,147,13), start=bits(b,160,32), parent=bits(b,192,32))
            else:
                info.update(size=bits(b,128,27), offset=bits(b,155,13), start=bits(b,168,32),
                            index_count=bits(b,200,16), parent=bits(b,216,32))
        elif typ in (2, 9):
            n = 32 if typ == 2 else 40
            b = self.meta_read(pos, off, n)
            shift = 0 if typ == 2 else 32
            info.update(start=bits(b,96+shift,64), fragment=bits(b,160+shift,32),
                        offset=bits(b,192+shift,32), size=bits(b,224+shift,32 if typ == 2 else 64))
            if typ == 9:
                info['nlink'] = bits(b,96,32)
            count = info['size'] // self.block_size
            if info['fragment'] == 0xffffffff and info['size'] % self.block_size:
                count += 1
            require(count * 4 <= self.used, 'excessive data block count')
            b = self.meta_read(pos, off, n + count * 4)[n:]
            info['block_sizes'] = list(struct.unpack('<' + 'I' * count, b))
        elif typ == 3:
            b = self.meta_read(pos, off, 18)
            n = bits(b,128,16)
            info.update(nlink=bits(b,96,32), target=self.meta_read(pos,off,18+n)[18:].decode('utf-8','surrogateescape'))
        else:
            raise ImageError(f'unobserved inode type {typ}; fixed-layout build unsupported')
        return info

    def directory(self, info):
        n = info['size'] - 3
        require(0 <= n <= 8 * 1024 * 1024, 'invalid directory size')
        b = self.meta_read(self.dtable + info['start'], info['offset'], n)
        pos, entries = 0, []
        while pos < len(b):
            require(pos + 9 <= len(b), 'truncated directory header')
            count, start, ino = struct.unpack_from('<BII', b, pos)
            pos += 9
            for _ in range(count + 1):
                require(pos + 5 <= len(b), 'truncated directory entry')
                e = b[pos:pos + 5]
                off, typ, length = bits(e,0,13), bits(e,13,3), bits(e,16,8)+1
                delta = struct.unpack_from('<h', e, 3)[0]
                pos += 5
                require(pos + length <= len(b), 'truncated directory name')
                name = b[pos:pos + length].decode('utf-8', 'surrogateescape')
                pos += length
                require(name not in ('','.','..') and not any(c in name for c in '/\\:\0'), 'unsafe directory name')
                entries.append((name, (start << 16) | off, typ, ino + delta))
        return entries

    def _walk(self, path, ref, dirs, stack):
        require(path not in self.entries, 'duplicate directory path')
        require(len(stack) <= 256, 'excessive directory depth')
        info = self.inode(ref)
        self.entries[path] = info
        if info['type'] in (1, 8):
            require(ref not in dirs, 'directory cycle or alias')
            dirs.add(ref)
            for name, child, typ, ino in self.directory(info):
                child_path = path + '/' + name if path else name
                self._walk(child_path, child, dirs, stack | {ref})
                got = self.entries[child_path]
                require(got['inode_number'] == ino, 'directory inode number mismatch')
                require((1 if got['type'] == 8 else 2 if got['type'] == 9 else got['type']) == typ, 'directory inode type mismatch')

    def segments(self, info):
        """(logical start, physical slot, encoded size, slot offset, byte count)."""
        logical, pos = 0, info['start']
        result = []
        for encoded in info['block_sizes']:
            n = min(self.block_size, info['size'] - logical)
            require(not encoded & ~0x1ffffff, 'unknown data size flags')
            require(encoded == 0 or encoded & 0xffffff, 'empty non-sparse slot')
            result.append((logical, pos, encoded, 0, n))
            logical += n
            pos += encoded & 0xffffff
        if logical < info['size']:
            require(info['fragment'] < len(self.fragments), 'invalid fragment index')
            p, encoded, _ = self.fragments[info['fragment']]
            result.append((logical, p, encoded, info['offset'], info['size'] - logical))
        return result

    def data_block(self, pos, encoded):
        key = pos, encoded
        if key in self._data_cache:
            self._data_cache.move_to_end(key)
            return self._data_cache[key]
        n = encoded & 0xffffff
        require(0 < n <= self.block_size + 1024, 'invalid data slot size')
        require(119 <= pos and pos + n <= self.itable, 'data extent overlaps tables')
        b = self.read(pos, n)
        plain = b if encoded & 0x1000000 else inflate_sony(b, self.block_size)
        require(len(plain) <= self.block_size, 'data block too large')
        self._data_cache[key] = plain
        if len(self._data_cache) > 128:
            self._data_cache.popitem(last=False)
        return plain

    def file_bytes(self, path):
        info = self.entries[path]
        require(info['type'] in (2,9), 'not a regular file')
        out = bytearray()
        for logical, pos, encoded, off, n in self.segments(info):
            plain = self.data_block(pos, encoded) if encoded else bytes(n)
            piece = plain[off:off+n]
            require(len(piece) == n and len(out) == logical, 'file block length mismatch')
            out.extend(piece)
        require(len(out) == info['size'], 'file length mismatch')
        return bytes(out)

    def _validate_extents(self):
        extents = {}
        for info in self.entries.values():
            if info['type'] in (2,9):
                for _, pos, encoded, _, _ in self.segments(info):
                    if encoded:
                        require(pos not in extents or extents[pos] == encoded, 'conflicting data slot descriptors')
                        extents[pos] = encoded
        for pos, encoded, _ in self.fragments:
            require(pos not in extents or extents[pos] == encoded, 'fragment slot conflict')
            extents[pos] = encoded
        end = 119
        for pos, encoded in sorted(extents.items()):
            n = encoded & 0xffffff
            require(pos >= end and 0 < n and pos + n <= self.itable, 'overlapping/invalid data extents')
            end = pos + n
        self.extents = extents

    def inventory(self, hashes=True):
        result = []
        for path, info in self.entries.items():
            row = dict(path=path, **info)
            if hashes and info['type'] in (2,9):
                row['sha256'] = sha(self.file_bytes(path))
            result.append(row)
        return dict(partition_size=len(self.raw), bytes_used=self.used, trailing_bytes=len(self.raw)-self.used,
                    partition_sha256=sha(self.raw), entries=result,
                    type_counts=dict(Counter(i['type'] for i in self.entries.values())))

    def rebuild(self, replacements):
        """Same-length regular-file replacements only. Full readback is mandatory."""
        slots, requested = {}, {}
        for path, content in replacements.items():
            require(path in self.entries, f'path not found: {path}')
            info = self.entries[path]
            require(info['type'] in (2,9), f'not a regular file: {path}')
            content = bytes(content)
            require(len(content) == info['size'], f'file size must remain {info["size"]}: {path}')
            requested[path] = content
            for logical, pos, encoded, off, n in self.segments(info):
                piece = content[logical:logical+n]
                if not encoded:
                    require(not any(piece), 'cannot allocate a sparse block in fixed layout')
                    continue
                key = (pos, encoded)
                original = self.data_block(pos, encoded)
                require(off + n <= len(original), 'replacement exceeds block output')
                if key not in slots:
                    slots[key] = (bytearray(original), bytearray(len(original)))
                plain, touched = slots[key]
                for at, value in enumerate(piece, off):
                    require(not touched[at] or plain[at] == value, 'conflicting edits to aliased data')
                    plain[at], touched[at] = value, 1
        output = bytearray(self.raw)
        changed = []
        for (pos, encoded), (plain, _) in sorted(slots.items()):
            original = self.data_block(pos, encoded)
            if bytes(plain) == original:
                continue
            size = encoded & 0xffffff
            replacement = (bytes(plain) if encoded & 0x1000000 else
                           compress_exact(bytes(plain), size - 4) + struct.pack('<I', len(plain)))
            require(len(replacement) == size, 'slot length changed')
            output[pos:pos+size] = replacement
            changed.append(dict(offset=pos, stored_size=size, decoded_size=len(plain),
                                before_sha256=sha(self.raw[pos:pos+size]), after_sha256=sha(replacement)))
        built = Image(output)
        require(built.super == self.super and built.entries == self.entries, 'filesystem layout changed')
        require(output[self.itable:] == self.raw[self.itable:] and output[:119] == self.raw[:119],
                'superblock, metadata or trailing bytes changed')
        files_checked = 0
        for path, info in self.entries.items():
            if info['type'] in (2,9):
                expected = requested[path] if path in requested else self.file_bytes(path)
                require(built.file_bytes(path) == expected, f'unexpected file change (possible alias): {path}')
                files_checked += 1
        report = dict(mode='fixed-layout-same-length', original_sha256=sha(self.raw), rebuilt_sha256=sha(output),
                      partition_size=len(output), bytes_used=self.used, changed_slots=changed,
                      requested_files=sorted(requested), regular_files_verified=files_checked,
                      all_inode_metadata_unchanged=True, all_table_offsets_unchanged=True,
                      metadata_and_trailer_byte_identical=True, device_compatibility='not tested')
        return bytes(output), report

