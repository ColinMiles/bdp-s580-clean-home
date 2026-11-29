"""Offline CLI. Run `python tool.py --help`. Outputs must not already exist."""
# Why needed: gives the documented workflow one interface for offline inspection
# and evidence generation without running firmware code.
import argparse
import json
from pathlib import Path
import sys

import prml
from squashfs31 import Image
import envelope


def new_file(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb') as stream:
        stream.write(data)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='action',required=True)
    for name in ('prml-read','prml-write'):
        q = sub.add_parser(name)
        q.add_argument('input',type=Path)
        q.add_argument('output',type=Path)
    q = sub.add_parser('sqfs-inspect')
    q.add_argument('image',type=Path)
    q.add_argument('output',type=Path)
    q = sub.add_parser('sqfs-rebuild',help='same-length regular-file replacements, fixed slots, mandatory readback')
    q.add_argument('image',type=Path)
    q.add_argument('manifest',type=Path,help='JSON {"replacements": {"image/path": "local-file"}}; local paths relative to manifest')
    q.add_argument('output',type=Path,help='standalone offline .sqfs artifact; not update media')
    q.add_argument('report',type=Path)
    q = sub.add_parser('envelope-check')
    q.add_argument('bin',type=Path)
    q.add_argument('id',type=Path)
    q.add_argument('table',type=Path)
    q.add_argument('output',type=Path)
    a = p.parse_args()
    # Preflight all destinations; never overwrite an original or a prior result.
    destinations = [a.output]
    if a.action == 'sqfs-rebuild':
        destinations.append(a.report)
    if len({x.resolve() for x in destinations}) != len(destinations) or any(x.exists() for x in destinations):
        p.error('output paths must be distinct and must not exist')
    if a.action == 'prml-read':
        new_file(a.output,prml.to_json(a.input.read_bytes()).encode('utf-8'))
    elif a.action == 'prml-write':
        result = prml.encode(json.loads(a.input.read_text(encoding='utf-8')))
        prml.decode(result)
        new_file(a.output,result)
    elif a.action == 'sqfs-inspect':
        result = Image(a.image.read_bytes()).inventory()
        new_file(a.output,(json.dumps(result,indent=2)+'\n').encode())
    elif a.action == 'sqfs-rebuild':
        plan = json.loads(a.manifest.read_text(encoding='utf-8'))
        replacements = {name:(a.manifest.parent/local).read_bytes() for name,local in plan['replacements'].items()}
        result, report = Image(a.image.read_bytes()).rebuild(replacements)
        new_file(a.output,result)
        new_file(a.report,(json.dumps(report,indent=2)+'\n').encode())
    else:
        table,inverse = envelope.substitution(a.table)
        _,result = envelope.audit(a.bin.read_bytes(),a.id.read_bytes(),table,inverse)
        new_file(a.output,(json.dumps(result,indent=2)+'\n').encode())


if __name__ == '__main__':
    try:
        main()
    except (ValueError,KeyError,OSError) as exc:
        print(f'ERROR: {exc}',file=sys.stderr)
        sys.exit(1)

