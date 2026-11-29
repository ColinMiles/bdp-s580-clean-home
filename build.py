"""Rebuild the exact S580 0635 experiment from hash-pinned Sony inputs.

Never connects to, burns media for, or installs firmware on a player.
"""
# Why needed: provides one reproducible, hash-guarded path from official inputs
# to the experimental ISO and its offline validation evidence.
import argparse
import base64
import ctypes
import ctypes.util
import json
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / 'tools'))
from squashfs31 import Image, require, sha
import squashfs31
from deflate_slots import FitError, compress_exact, pad_stream
from envelope import audit, lane_xor, substitution
from menu_plan import lint
from xdb_rewrite import inventory
import prml

PROFILE_DIR = ROOT / 'profiles/bdp-s580-m07-r0631'


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def apply_edits(source, patch):
    require(len(source) == patch['bytes'] and sha(source) == patch['source_sha256'], 'patch input identity differs: '+patch['path'])
    result = bytearray(source)
    end = 0
    for edit in patch['edits']:
        at = edit['offset']
        before, after = bytes.fromhex(edit['before']), bytes.fromhex(edit['after'])
        require(isinstance(at, int) and at >= end and len(before) > 0 and len(before) == len(after), 'invalid/overlapping patch')
        require(at + len(before) <= len(source) and source[at:at+len(before)] == before, 'patch preimage differs')
        result[at:at+len(before)] = after
        end = at + len(before)
    require(sha(result) == patch['target_sha256'], 'patch output identity differs')
    return bytes(result)


def slot_compressor(library):
    def fit(plain, size):
        try:
            return compress_exact(plain, size)
        except FitError:
            pass
        selected = library or ctypes.util.find_library('deflate')
        require(selected, 'slot needs libdeflate; supply --libdeflate PATH to your installed library')
        lib = ctypes.CDLL(str(selected))
        ptr, count = ctypes.c_void_p, ctypes.c_size_t
        lib.libdeflate_alloc_compressor.argtypes = [ctypes.c_int]
        lib.libdeflate_alloc_compressor.restype = ptr
        lib.libdeflate_free_compressor.argtypes = [ptr]
        lib.libdeflate_zlib_compress.argtypes = [ptr, ptr, count, ptr, count]
        lib.libdeflate_zlib_compress.restype = count
        for level in range(12, 5, -1):
            compressor = lib.libdeflate_alloc_compressor(level)
            require(compressor, 'compressor allocation failed')
            output = ctypes.create_string_buffer(size)
            try:
                n = lib.libdeflate_zlib_compress(compressor, plain, len(plain), output, size)
            finally:
                lib.libdeflate_free_compressor(compressor)
            if n:
                try:
                    result = pad_stream(output.raw[:n], size, len(plain))
                except FitError:
                    continue
                require(zlib.decompress(result) == plain, 'slot readback differs')
                return result
        raise FitError('no fixed-length compressed fit; refusing relocation')
    return fit


def independent_inventory(partition, dest):
    source = (ROOT/'tools/reference_sqfs_extract.py').read_text(encoding='utf-8')
    changes = {
        'BASE = pathlib.Path(__file__).resolve().parent': 'BASE = pathlib.Path('+repr(str(dest))+')',
        "SOURCE = BASE / 'part_17_rootfs_normal.bin'": 'SOURCE = pathlib.Path('+repr(str(partition))+')',
        'dest.write_bytes(content)': 'pass  # independent readback; do not extract payloads',
    }
    for before, after in changes.items():
        require(source.count(before) == 1, 'reference-reader adaptation contract changed')
        source = source.replace(before, after)
    dest.mkdir()
    script = dest/'reader.py'
    script.write_text(source, encoding='utf-8')
    result = subprocess.run([sys.executable, str(script)], capture_output=True, text=True)
    require(result.returncode == 0, 'independent reader failed: '+result.stderr)
    report = read_json(dest/'sqfs_inventory.json')
    require(not report['errors'], 'independent reader reported errors')
    return report


def make_iso(layout, members):
    image = bytearray(layout['bytes'])
    seen = set()
    for block in layout['metadata_blocks']:
        at = block['offset']
        plain = zlib.decompress(base64.b64decode(block['zlib_base64'], validate=True))
        require(at % 2048 == 0 and at not in seen and len(plain) == 2048 and at+2048 <= len(image), 'invalid ISO metadata block')
        seen.add(at)
        image[at:at+2048] = plain
    require(sha(image) == layout['metadata_sha256'], 'ISO metadata identity differs')
    require(set(members) == set(layout['members']), 'unexpected ISO member set')
    spans = []
    for name, data in members.items():
        spec = layout['members'][name]
        at, size = spec['offset'], spec['size']
        require(at % 2048 == 0 and size == len(data) and 0 <= at <= len(image)-size, 'ISO extent differs')
        require(not any(image[at:at+size]), 'ISO payload would overwrite metadata or another member')
        require(all(at+size <= start or at >= end for start,end in spans), 'overlapping ISO members')
        spans.append((at,at+size))
        image[at:at+size] = data
    return bytes(image)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bin', required=True, type=Path, dest='firmware_bin')
    parser.add_argument('--id', required=True, type=Path, dest='firmware_id')
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--libdeflate', help='Installed libdeflate shared library; not bundled')
    parser.add_argument('--tar', default='tar', help='libarchive tar executable with ISO support')
    parser.add_argument('--sevenzip', help='Optional second independent ISO reader')
    args = parser.parse_args()
    require(not args.output.exists(), 'output already exists; choose a fresh directory')
    profile = read_json(PROFILE_DIR/'profile.json')
    patches = read_json(PROFILE_DIR/'patches-0635.json')['files']
    source, source_id = args.firmware_bin.read_bytes(), args.firmware_id.read_bytes()
    require(sha(source) == profile['source_bin_sha256'] and sha(source_id) == profile['source_id_sha256'], 'not the exact supported Sony source pair')
    decode, encode = substitution(ROOT/'tools/hex_substitution_01')
    audit(source, source_id, decode, encode)
    decoded, ident = bytearray(source.translate(decode)), bytearray(source_id.translate(decode))
    start, size = profile['rootfs_offset'], profile['rootfs_size']
    stock_fs = bytes(decoded[start:start+size])
    require(sha(stock_fs) == profile['source_rootfs_sha256'], 'stock filesystem identity differs')
    stock = Image(stock_fs)
    require(len({p['path'] for p in patches}) == len(patches), 'duplicate patch path')
    replacements = {p['path']: apply_edits(stock.file_bytes(p['path']), p) for p in patches}
    registry = replacements['res/X2/__system/hsinchuReg.xdb']
    inventory(registry)
    menu = lint(registry, {'profile':'clean-home-0635'})
    require(menu['expected_ready_before'] == 5, 'wrong plugin readiness count')
    for name, data in replacements.items():
        if name.endswith('.prml'):
            require(prml.encode(prml.decode(data)) == data, 'PRML round-trip failed')
    squashfs31.compress_exact = slot_compressor(args.libdeflate)
    rebuilt, report = stock.rebuild(replacements)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=args.output.parent) as temp:
        temp = Path(temp)
        old_part, new_part = temp/'stock.sqfs', temp/'new.sqfs'
        old_part.write_bytes(stock_fs)
        new_part.write_bytes(rebuilt)
        old_manifest = independent_inventory(old_part, temp/'stock-check')
        new_manifest = independent_inventory(new_part, temp/'new-check')
        expected = {r['path']: dict(r) for r in old_manifest['entries']}
        for path,data in replacements.items(): expected[path]['sha256'] = sha(data)
        require(expected == {r['path']: r for r in new_manifest['entries']}, 'independent filesystem delta differs')
        require(old_manifest['superblock'] == new_manifest['superblock'], 'independent superblock differs')
        decoded[start:start+size] = rebuilt
        decoded[16:26] = ident[16:26] = profile['target_version'].encode('ascii')
        main_at, main_size = struct.unpack_from('<II', decoded, 0xe0)
        target = bytes(a ^ b ^ 255 for a,b in zip(b'XoRS',b'SRoX'))
        field = profile['inner_checksum_offset']
        require(decoded[field-4:field] == b'XoRS' and decoded[field+4:field+8] == b'SRoX', 'checksum field differs')
        current = lane_xor(bytes(decoded[main_at:main_at+main_size]),4)
        for lane in range(4): decoded[field+lane] ^= current[lane] ^ target[lane]
        require(lane_xor(bytes(decoded[main_at:main_at+main_size]),4) == target, 'inner checksum failed')
        binary = bytes(decoded).translate(encode)
        ident[0x54:0x5c] = lane_xor(binary,8)
        require(ident[:0x54] == decoded[:0x54] and ident[0x5c:] == decoded[0x5c:160], 'ID/header differs')
        expected_body = bytearray(source.translate(decode))
        for lo,hi in ((16,26),(start,start+size),(field,field+4)): expected_body[lo:hi] = decoded[lo:hi]
        require(expected_body == decoded, 'body changed outside approved regions')
        members = {'MSB07-FW.BIN':binary, 'MSB07-FW.ID':bytes(ident).translate(encode)}
        image = make_iso(read_json(PROFILE_DIR/'cd-layout.json'), members)
        stage = temp/'release'
        stage.mkdir()
        iso = stage/profile['reference_iso']
        iso.write_bytes(image)
        listing = subprocess.check_output([args.tar,'-tf',str(iso)],text=True)
        require(set(listing.splitlines()) - {'.','./'} == set(members), 'ISO root names differ')
        for name,data in members.items():
            require(subprocess.check_output([args.tar,'-xOf',str(iso),name]) == data, 'tar readback differs')
            (stage/name).write_bytes(data)
        if args.sevenzip:
            extracted = temp/'sevenzip'
            subprocess.run([args.sevenzip,'x','-tIso','-y','-o'+str(extracted),str(iso)],check=True,stdout=subprocess.DEVNULL)
            require({p.name for p in extracted.iterdir()} == set(members), '7-Zip root names differ')
            for name,data in members.items(): require((extracted/name).read_bytes() == data, '7-Zip readback differs')
        report.update(package_version=profile['target_version'], hardware_test='pending',
            iso_sha256=sha(image), reference_iso_sha256=profile['reference_iso_sha256'],
            byte_identical_to_reference_iso=sha(image)==profile['reference_iso_sha256'],
            independent_filesystem_entries=len(expected),
            replacements_sha256={p:sha(b) for p,b in replacements.items()},
            iso_readers=['tar']+(['7-Zip'] if args.sevenzip else []),
            python=sys.version.split()[0], zlib=zlib.ZLIB_RUNTIME_VERSION)
        (stage/'build-validation.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
        sums = ''.join(f'{sha(p.read_bytes())}  {p.name}\n' for p in sorted(stage.iterdir()))
        (stage/'SHA256SUMS').write_text(sums,encoding='ascii')
        stage.rename(args.output)
    print(json.dumps(report,indent=2))


if __name__ == '__main__':
    main()

