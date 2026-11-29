"""Read-only Sony xDb reader and registration-plan linter.

This linter leaves the database untouched. Use xdb_rewrite.py for the separate
offline rewrite of the pinned artifact pair. Counts reflect registry entries.
"""
# Why needed: lets reviewers inspect and lint proposed menu registrations before
# the separate, explicitly scoped xDb rewrite is performed.
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct


class PlanError(ValueError):
    pass


def check(value, message):
    if not value:
        raise PlanError(message)


class Registry:
    def __init__(self, data):
        self.data = bytes(data)
        check(len(data) == 98304, 'only the observed 98,304-byte xDb profile is supported')
        self.records = []
        self.seen = set()
        self.walk(0xa0, '', None, 0)

    def u32(self, pos):
        check(0 <= pos <= len(self.data)-4, 'integer outside xDb')
        return struct.unpack_from('<I', self.data, pos)[0]

    def location(self, node):
        pos = (node >> 16)*0x4000 + (node & 0xffc0)
        check(0 <= pos <= len(self.data)-64, 'node outside xDb')
        check(self.data[pos+4] == node & 255, 'stale node generation')
        return pos

    def text(self, node, value=False):
        pos = self.location(node)
        name_length, = struct.unpack_from('<H', self.data, pos+6)
        size = self.u32(pos+0x10) if value else name_length
        offset = (name_length+3)&~3 if value else 0
        chunks = [self.data[pos+0x24:pos+64]]
        seen = {node}
        nxt = self.u32(pos)
        while nxt:
            check(nxt not in seen, 'cyclic extension chain')
            seen.add(nxt)
            at = self.location(nxt)
            chunks.append(self.data[at+8:at+64])
            nxt = self.u32(at)
        data = b''.join(chunks)
        check(offset+size <= len(data), 'string exceeds extension chain')
        raw = data[offset:offset+size]
        if value and any(x < 32 and x not in (9,10,13) for x in raw):
            return {'hex':raw.hex()}
        try:
            return raw.decode('utf-8')
        except UnicodeError:
            check(value, 'non-UTF8 key name')
            return {'hex':raw.hex()}

    def walk(self, node, path, parent, depth):
        if not node:
            return
        check(depth <= 256 and node not in self.seen, 'cyclic or excessive xDb tree')
        self.seen.add(node)
        pos = self.location(node)
        if parent is not None:
            check(self.u32(pos+0x20) == parent, 'parent ID mismatch')
        self.walk(self.u32(pos+0x18), path, parent, depth+1)
        name = self.text(node)
        check(name and '/' not in name and '\0' not in name, 'invalid key name')
        full = path+'/'+name
        value_node = self.u32(pos+0x14)
        self.records.append(dict(path=full,node_id=hex(node),file_offset=pos,name=name,
                                 type_byte=self.data[pos+5],value_node_id=hex(value_node) if value_node else None,
                                 value=self.text(value_node,True) if value_node else None))
        self.walk(self.u32(pos+0x10), full, node, depth+1)
        self.walk(self.u32(pos+0x1c), path, parent, depth+1)


def descriptor(value, plugin):
    check(isinstance(value,str), 'registration must contain a string')
    tokens = value.split(';')
    check(tokens[0].startswith('pack:'), 'unobserved registration URI')
    check(all(len(t.encode('utf-8')) < 256 for t in tokens), 'descriptor exceeds observed node string capacity')
    # Observed consumer: token zero is resource, token one is decimal category,
    # later key=value tokens include wait. Keep policy stricter than strtol:
    # reject signs, overflow, junk suffixes and duplicate wait tokens.
    category = 0
    wait = 0
    if len(tokens) >= 2:
        check(not tokens[1] or re.fullmatch('[0-9]+',tokens[1]), 'ambiguous category number')
        category = int(tokens[1] or 0)
    seen = set()
    for token in tokens[2:]:
        check('=' in token, 'unobserved option token')
        key,value = token.split('=',1)
        check(key not in seen, 'duplicate option')
        seen.add(key)
        check(key == ('wait' if plugin else 'order'), 'unobserved descriptor option')
        check(re.fullmatch('[0-9]+',value), 'ambiguous numeric option')
        n = int(value)
        check(n <= 0x7fffffff, 'numeric option out of range')
        if key == 'wait':
            check(n in (0,1), 'wait weight outside the observed zero/one policy')
            wait = n
    return dict(resource=tokens[0],category=category,wait=wait)


CORE = {'/system/xMB/plugin/01','/system/xMB/plugin/08','/system/xMB/plugin/09',
        '/system/xMB/plugin/51','/system/xMB/category/00','/system/xMB/category/01'}

# The initial conservative profile retains the BD-data and search shortcuts.
# The owner's 0635 request explicitly removes those Home entries. This named
# profile protects Music as well as Video/Settings; it does not delete their
# playback engines or the omitted plugins' payloads. See CLEAN-HOME-0635.md.
CLEAN_HOME_CORE = {'/system/xMB/plugin/01','/system/xMB/plugin/06',
                   '/system/xMB/plugin/08','/system/xMB/category/00',
                   '/system/xMB/category/01'}


def lint(data, plan):
    profile = plan.get('profile', 'initial-conservative')
    check(profile in ('initial-conservative', 'clean-home-0635'), 'unknown menu profile')
    core = CLEAN_HOME_CORE if profile == 'clean-home-0635' else CORE
    registry = Registry(data)
    entries = {r['path']:r for r in registry.records}
    requested = plan.get('omit_registrations',[])
    check(isinstance(requested,list), 'omit_registrations must be a list')
    omit = []
    for item in requested:
        path = item['path'] if isinstance(item,dict) else item
        check(isinstance(path,str) and path in entries, 'unknown omitted registration')
        check(re.fullmatch(r'/system/xMB/(plugin|category)/[^/]+',path), 'only registration leaves may be omitted')
        check(path not in core, 'core disc/settings registration must be retained')
        check(path not in omit, 'duplicate omission')
        if isinstance(item,dict):
            check('value' not in item or item['value']==entries[path]['value'], 'proposal value differs from current xDb')
            for key in ('node_id','file_offset','value_node_id'):
                check(key not in item or item[key]==entries[path][key], 'stale proposal locator: '+key)
        omit.append(path)
    check(core <= entries.keys(), 'missing required core registrations')
    if profile == 'clean-home-0635':
        for suffix, owner in (('plugin/01','Plugin_Settings'), ('plugin/06','Plugin_Music'),
                              ('plugin/08','Plugin_Video'), ('category/00','Category_Video'),
                              ('category/01','Category_Settings')):
            check(entries['/system/xMB/'+suffix]['value'].startswith('pack:xMB_'+owner+'/'),
                  'wrong owner for required local-media registration')
    for item in plan.get('explicitly_retain',[]):
        path = item['path'] if isinstance(item,dict) else item
        check(path in entries and path not in omit, 'explicit retention conflicts with omission or registry')
        if isinstance(item,dict):
            check('value' not in item or item['value']==entries[path]['value'], 'retention value differs from registry')
    baseline,remaining,resources = [],[],set()
    warnings = []
    for path,entry in entries.items():
        if not re.fullmatch(r'/system/xMB/plugin/[^/]+',path):
            continue
        parsed = descriptor(entry['value'],True)
        check(parsed['resource'] not in resources, 'duplicate resource could be deduplicated while wait count still accumulates')
        resources.add(parsed['resource'])
        row = dict(path=path,**parsed)
        baseline.append(row)
        if path not in omit:
            remaining.append(row)
            if not parsed['wait']:
                warnings.append(path+': wait=0 does not disable queueing and may allow early completion')
    for path,entry in entries.items():
        if re.fullmatch(r'/system/xMB/category/[^/]+',path):
            # Category syntax differs: resource;;order=N, or resource alone.
            descriptor(entry['value'],False)
    expected_before = sum(x['wait'] for x in baseline)
    expected_after = sum(x['wait'] for x in remaining)
    check(expected_after > 0, 'zero-ready-count proposal outside the initial disc-only scope')
    return dict(status='STATIC_LOGICAL_PLAN_ONLY',profile=profile,registry_sha256=hashlib.sha256(data).hexdigest(),
                registry_nodes=len(entries),plugin_count_before=len(baseline),plugin_count_after=len(remaining),
                expected_ready_before=expected_before,expected_ready_after=expected_after,
                omitted_paths=omit,retained_plugins=remaining,core_registrations_retained=True,
                warnings=warnings,
                readiness_contract=dict(count_message='0x64',ready_message='0x66',
                    expected_count_field='XLauncherAppBase+0x17c',observed_count_field='XLauncherAppBase+0x170',
                    completion='exact count equality, or immediate completion for zero expected'),
                physical_xdb_modified=False,payloads_deleted=False,device_tested=False,
                remaining_requirements=['native player startup/dispatch guards are separate from XMB registration',
                    'run the standalone xDb writer and structural checks for a physical candidate',
                    'persistent overlays and player boot/disc behavior require runtime validation'])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('xdb',type=Path)
    p.add_argument('proposal',type=Path)
    p.add_argument('new_report',type=Path)
    a = p.parse_args()
    report = lint(a.xdb.read_bytes(),json.loads(a.proposal.read_text(encoding='utf-8')))
    with a.new_report.open('x',encoding='utf-8') as f:
        json.dump(report,f,indent=2)
        f.write('\n')
    print(json.dumps({k:report[k] for k in ('status','plugin_count_before','plugin_count_after','expected_ready_before','expected_ready_after')}))


if __name__ == '__main__':
    main()

