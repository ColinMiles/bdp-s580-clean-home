"""Check current documentation, release identities, and publication hygiene."""
# Why needed: catches broken local links, mismatched release identity data, and
# accidental inclusion of generated or private material before publication.
from pathlib import Path
import hashlib
import json
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
errors = []
current = [*ROOT.glob('*.md'), *ROOT.joinpath('docs').glob('*.md'), ROOT/'releases/0635/README.md']
links = 0
for page in current:
    text = page.read_text(encoding='utf-8')
    for target in re.findall(r'\[[^\]]*\]\(([^)]+)\)',text):
        target=target.split('#',1)[0]
        if not target or re.match(r'\w+://',target) or target.startswith('mailto:'):continue
        links += 1
        if not (page.parent/target).exists():errors.append(f'missing link: {page.relative_to(ROOT)} -> {target}')
profile=json.loads((ROOT/'profiles/bdp-s580-m07-r0631/profile.json').read_text())
receipt=json.loads((ROOT/'releases/0635/validation.json').read_text())
if profile['reference_iso_sha256'] != receipt['iso_sha256']:errors.append('release/profile ISO hashes differ')
if receipt['package_version'] != 'M07.R.0635':errors.append('wrong release version')
scanned=0
for p in ROOT.rglob('*'):
    if not p.is_file():continue
    rel=p.relative_to(ROOT)
    if any(x in ('.git','dist','firmware','build','__pycache__') for x in rel.parts):continue
    scanned+=1
    if p.stat().st_size > 2_000_000:errors.append('unexpected large source file: '+str(rel))
    if p.suffix.lower() in ('.iso','.bin','.dll','.so','.rel','.xdb'):errors.append('payload in source tree: '+str(rel))
    if p.suffix.lower() in ('.md','.py','.json','.yml','.ps1'):
        text=p.read_text(encoding='utf-8')
        if re.search(r'[A-Z]:[\\/]Users[\\/][^<>\s]+',text,re.I):errors.append('personal absolute path: '+str(rel))
        if re.search(r'(?:ghp_|github_pat_)[A-Za-z0-9_]{20,}|-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----',text):errors.append('credential-like content: '+str(rel))
assets=json.loads((ROOT/'releases/0635/assets.json').read_text())
checked=0
for item in assets['files']:
    receipt=ROOT/'releases/0635'/item['name']
    if receipt.exists() and hashlib.sha256(receipt.read_bytes()).hexdigest() != item['sha256']:
        errors.append('tracked release receipt mismatch: '+item['name'])
    p=ROOT/'dist/0635'/item['name']
    if p.exists():
        checked+=1
        if p.stat().st_size != item['bytes'] or hashlib.sha256(p.read_bytes()).hexdigest() != item['sha256']:errors.append('release asset mismatch: '+item['name'])
print(json.dumps(dict(source_files=scanned,current_document_links=links,local_assets_verified=checked,errors=errors),indent=2))
sys.exit(bool(errors))

