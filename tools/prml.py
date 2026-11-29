"""Sony observed PRML profile: ordered tree reader/writer, no firmware execution.

The allocation formula is corroborated by libX2's xRODOM decompressor and the
M07.R.0631 resource corpus. This is not a general XML or arbitrary PRML codec.
"""
# Why needed: decodes and encodes the observed compiled resource format so menu
# resources can be inspected or checked without treating them as plain XML.
import json
import re
import struct


class FormatError(ValueError):
    pass


def align4(n):
    return (n + 3) & ~3


def _utf8(value, label):
    if not isinstance(value, str) or '\0' in value:
        raise FormatError(f'{label} must be a string without NUL')
    try:
        return value.encode('utf-8')
    except UnicodeError as exc:
        raise FormatError(f'invalid UTF-8 {label}') from exc


def _tag(value):
    b = _utf8(value, 'tag')
    if not b or not re.fullmatch(r'[\w:\-]+', value):
        raise FormatError('unsupported or empty tag')
    return b


def encode(document):
    """Build headers/flags/allocation from an ordered JSON-compatible tree."""
    if not isinstance(document, dict) or document.get('format') != 'sony-prml-observed-v1':
        raise FormatError('wrong document format')
    roots = document.get('roots')
    if not isinstance(roots, list) or not roots:
        raise FormatError('at least one root required')
    records = bytearray()
    allocation = 24
    seen = set()

    def emit(node, sibling, depth):
        nonlocal allocation
        if depth > 256 or not isinstance(node, dict) or id(node) in seen:
            raise FormatError('invalid tree, repeated object, or excessive depth')
        seen.add(id(node))
        tag = _tag(node.get('tag'))
        attrs, children = node.get('attrs', []), node.get('children', [])
        if not isinstance(attrs, list) or not isinstance(children, list):
            raise FormatError('attrs and children must be lists')
        has_attrs = node.get('attribute_table', bool(attrs))
        if type(has_attrs) is not bool or (attrs and not has_attrs):
            raise FormatError('invalid attribute_table flag')
        if len(attrs) > 10000:
            raise FormatError('excessive attributes')
        header_size = 28 + align4(len(tag) + 1)
        flags = (header_size << 4) | 1
        aux = int(has_attrs) | (2 if children else 0) | (4 if sibling else 0)
        records.extend(struct.pack('<II', flags, aux) + tag + b'\0')
        records.extend(bytes(-len(records) % 4))
        if has_attrs:
            records.extend(struct.pack('<I', len(attrs)))
        allocation += header_size + 4 * (len(attrs) + 2)
        for pair in attrs:
            if not isinstance(pair, (list, tuple)) or len(pair) != 2:
                raise FormatError('attribute must be [key, value]')
            key, value = _utf8(pair[0], 'key'), _utf8(pair[1], 'value')
            if not key:
                raise FormatError('empty attribute key')
            records.extend(key + b'\0' + value + b'\0')
            allocation += align4(len(key) + len(value) + 10)
        records.extend(bytes(-len(records) % 4))
        for i, child in enumerate(children):
            emit(child, i + 1 < len(children), depth + 1)

    for i, root in enumerate(roots):
        emit(root, i + 1 < len(roots), 0)
    if allocation > 0xffffffff:
        raise FormatError('allocation size overflow')
    return b'prml' + struct.pack('<I', allocation) + records


def decode(data):
    """Reject truncated records, bad flags, nonzero padding and size mismatch."""
    if len(data) < 8 or data[:4] != b'prml':
        raise FormatError('missing PRML header')
    pos = 8
    count = 0

    def uint():
        nonlocal pos
        if pos + 4 > len(data):
            raise FormatError('truncated integer')
        value, = struct.unpack_from('<I', data, pos)
        pos += 4
        return value

    def string():
        nonlocal pos
        end = data.find(b'\0', pos)
        if end < 0:
            raise FormatError('unterminated string')
        try:
            value = data[pos:end].decode('utf-8')
        except UnicodeError as exc:
            raise FormatError('invalid UTF-8') from exc
        pos = end + 1
        return value

    def padding():
        nonlocal pos
        end = align4(pos)
        if end > len(data) or any(data[pos:end]):
            raise FormatError('invalid padding')
        pos = end

    def node(depth):
        nonlocal count
        count += 1
        if depth > 256 or count > len(data) // 12:
            raise FormatError('excessive depth or record count')
        flags, aux = uint(), uint()
        tag = string()
        tagbytes = _tag(tag)
        if aux & ~7 or flags != ((28 + align4(len(tagbytes) + 1)) << 4) | 1:
            raise FormatError('unsupported element header')
        padding()
        n = uint() if aux & 1 else 0
        if n > 10000 or n > (len(data) - pos) // 3:
            raise FormatError('invalid attribute count')
        attrs = []
        for _ in range(n):
            key, value = string(), string()
            if not key:
                raise FormatError('empty attribute key')
            attrs.append([key, value])
        padding()
        children = []
        if aux & 2:
            while True:
                child, more = node(depth + 1)
                children.append(child)
                if not more:
                    break
        result = dict(tag=tag, attrs=attrs, children=children)
        if bool(aux & 1) != bool(attrs):
            result['attribute_table'] = bool(aux & 1)
        return result, bool(aux & 4)

    roots = []
    while True:
        root, more = node(0)
        roots.append(root)
        if not more:
            break
    if pos != len(data):
        raise FormatError('trailing records or bytes')
    result = dict(format='sony-prml-observed-v1', roots=roots)
    if encode(result) != data:
        raise FormatError('allocation/header mismatch or noncanonical encoding')
    return result


def to_json(data):
    return json.dumps(decode(data), indent=2, ensure_ascii=False) + '\n'

