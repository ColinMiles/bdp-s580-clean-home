"""Archive committed source and the verified local release, without Git secrets."""
# Why needed: creates a portable handoff containing tracked source and
# checksum-verified release assets, tied to the exact Git commit.
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output_directory',type=Path)
    args=parser.parse_args()
    status=subprocess.check_output(['git','status','--porcelain'],cwd=ROOT,text=True)
    if status:raise RuntimeError('commit source changes before making the handoff')
    commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
    paths=subprocess.check_output(['git','ls-files','-z'],cwd=ROOT).decode('utf-8').split('\0')
    source=[Path(p) for p in paths if p]
    manifest=json.loads((ROOT/'releases/0635/assets.json').read_text())
    assets=[]
    for item in manifest['files']:
        rel=Path('dist/0635')/item['name'];p=ROOT/rel
        if p.stat().st_size != item['bytes'] or hashlib.sha256(p.read_bytes()).hexdigest() != item['sha256']:
            raise RuntimeError('release asset mismatch: '+item['name'])
        assets.append(rel)
    assets.append(Path('dist/0635/SHA256SUMS'))
    args.output_directory.mkdir(parents=True,exist_ok=True)
    results=[]
    for suffix, files in [('source',source),('project-with-firmware',source+assets)]:
        output=args.output_directory/f'BDP-S580-clean-home-0635-{suffix}.zip'
        if output.exists():raise RuntimeError('archive already exists: '+str(output))
        prefix='bdp-s580-clean-home/'
        with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as archive:
            for rel in files:archive.write(ROOT/rel,prefix+rel.as_posix())
            archive.writestr(prefix+'ARCHIVE-PROVENANCE.txt',f'Source commit: {commit}\nFirmware package: M07.R.0635\nGitHub publication: not established by this archive\n')
        with zipfile.ZipFile(output) as archive:
            if archive.testzip() is not None:raise RuntimeError('archive CRC failure')
            if suffix == 'project-with-firmware':
                for item in manifest['files']:
                    blob=archive.read(prefix+'dist/0635/'+item['name'])
                    if hashlib.sha256(blob).hexdigest()!=item['sha256']:raise RuntimeError('archived asset hash mismatch')
        results.append(dict(file=output.name,bytes=output.stat().st_size,sha256=hashlib.sha256(output.read_bytes()).hexdigest(),source_commit=commit))
    receipt=args.output_directory/'BDP-S580-clean-home-0635-handoff.json'
    receipt.write_text(json.dumps(results,indent=2)+'\n')
    print(json.dumps(results,indent=2))


if __name__=='__main__':main()

