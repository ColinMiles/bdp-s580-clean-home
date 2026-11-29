"""Check a rebuilt partition against the original corpus and rewritten xDb."""
import argparse
import json
from pathlib import Path

from menu_plan import PlanError, check
from validate_corpus import independent_reader
from xdb_rewrite import inventory, node_offset, rewrite
from squashfs31 import sha

# Purpose: independently verify the rebuilt partition's reviewed xDb edits.
# Why needed: catches incorrect menu records, filesystem changes, and layout or
# hash drift before treating the rewrite as valid evidence.


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('analysis_directory', type=Path)
    parser.add_argument('proposal', type=Path)
    parser.add_argument('rebuilt_partition', type=Path)
    parser.add_argument('new_evidence_directory', type=Path)
    args = parser.parse_args()
    base = args.analysis_directory.resolve()
    out = args.new_evidence_directory.resolve()
    check(not out.exists(), 'evidence directory must be new')
    xdb_path = 'res/X2/__system/hsinchuReg.xdb'
    original = (base/'rootfs-extracted'/xdb_path).read_bytes()
    library = (base/'rootfs-extracted/usr/local/lib/libX2.so').read_bytes()
    proposal = json.loads(args.proposal.read_text(encoding='utf-8'))
    candidate, report = rewrite(original,library,proposal)
    check((report['before']['key_count'],report['after']['key_count'])==(669,665),'key census mismatch')
    check(report['after']['free_slots']-report['before']['free_slots']==12,'reclaimed-slot count mismatch')
    check(report['changed_blocks']==[0,1] and report['changed_bytes']==125,'unexpected write footprint')
    check(sha(candidate)=='20dde1b012976d65adbeeb6fa16315a5323d36521898e23c3d2b09930656162a',
          'rewrite differs from recorded candidate')

    # Failures that a logical path/value comparison alone would miss.
    negative = []
    for name,offset in [('subtree-size',node_offset(0x3ca0)+8),
                        ('physical-parent',node_offset(0x3460)+0xc),('allocator-count',0x0c),
                        ('allocator-primary-count',0x24)]:
        damaged = bytearray(candidate)
        damaged[offset] ^= 1
        try:
            inventory(damaged)
        except PlanError as exc:
            negative.append(dict(case=name,error=str(exc)))
        else:
            raise PlanError('structure validator accepted corruption: '+name)
    try:
        rewrite(candidate,library,proposal)
    except PlanError as exc:
        negative.append(dict(case='already rewritten input',error=str(exc)))
    else:
        raise PlanError('writer accepted a non-original xDb')

    out.mkdir(parents=True)
    reference = independent_reader(base,args.rebuilt_partition.resolve(),out/'reference-reader')
    baseline = json.loads((base/'sqfs_inventory.json').read_text(encoding='utf-8'))
    before = {e['path']:e for e in baseline['entries']}
    after = {e['path']:e for e in reference['entries']}
    check(before.keys()==after.keys(),'filesystem tree differs')
    check(before[xdb_path]['sha256']==sha(original) and after[xdb_path]['sha256']==sha(candidate),
          'reference reader did not recover exact rewritten xDb')
    before[xdb_path] = dict(before[xdb_path],sha256=sha(candidate))
    check(before==after,'another file or inode property changed')
    check(reference['superblock']==baseline['superblock'],'superblock differs')
    verified = dict(result='PASS', physical_rewrite=report, rejection_checks=negative,
                    independent_filesystem_entries=len(after), independent_regular_files=sum('sha256' in e for e in after.values()),
                    rebuilt_partition_sha256=reference['source_sha256'], only_changed_file=xdb_path,
                    device_playback_tested=False)
    (out/'validation.json').write_text(json.dumps(verified,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in verified.items() if k not in ('physical_rewrite','rejection_checks')},indent=2))


if __name__=='__main__':
    main()

