"""Prepare a fresh offline analysis directory from the official supplied BIN/ID.

Only our Python reference extractor is run; no code from the firmware is run.
Symlinks remain recorded metadata. Requires about 300 MB of free space.
"""
# Why needed: creates a fresh, repeatable offline workspace from the owner's
# official BIN/ID pair, keeping source inputs separate from generated evidence.
import argparse
import json
from pathlib import Path
import subprocess
import sys

import envelope
from squashfs31 import require


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('bin',type=Path)
    p.add_argument('id',type=Path)
    p.add_argument('new_analysis_directory',type=Path)
    a = p.parse_args()
    here = Path(__file__).resolve().parent
    dest = a.new_analysis_directory.resolve()
    require(not dest.exists(),'analysis directory must not already exist')
    table,inverse = envelope.substitution(here/'hex_substitution_01')
    encoded,ident = a.bin.read_bytes(),a.id.read_bytes()
    decoded,report = envelope.audit(encoded,ident,table,inverse)
    outer = next(x for x in report['outer'] if x['index']==8)
    part = next(x for x in report['binary_tables'][0]['entries'] if x['pid']==17)
    pos = outer['offset']+part['offset']
    dest.mkdir(parents=True)
    (dest/'MSB07-FW.BIN').write_bytes(encoded)
    (dest/'MSB07-FW.ID').write_bytes(ident)
    (dest/'hex_substitution_01').write_bytes((here/'hex_substitution_01').read_bytes())
    (dest/'part_17_rootfs_normal.bin').write_bytes(decoded[pos:pos+part['size']])
    (dest/'sqfs_extract.py').write_bytes((here/'reference_sqfs_extract.py').read_bytes())
    result = subprocess.run([sys.executable,str(dest/'sqfs_extract.py')],capture_output=True,text=True)
    (dest/'reference-extraction.stdout.txt').write_text(result.stdout,encoding='utf-8')
    (dest/'reference-extraction.stderr.txt').write_text(result.stderr,encoding='utf-8')
    require(result.returncode == 0,'reference extraction failed: '+result.stderr)
    inventory = json.loads((dest/'sqfs_inventory.json').read_text())
    require(not inventory['errors'] and inventory['entry_count']==2084,'reference inventory failed')
    (dest/'envelope-check.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(prepared=str(dest),entries=inventory['entry_count'],
                          source_sha256=report['bin_sha256'],device_accessed=False),indent=2))


if __name__ == '__main__':
    main()

