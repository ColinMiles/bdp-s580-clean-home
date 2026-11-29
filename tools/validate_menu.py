"""Corpus integration and rejection tests for read-only menu analysis tools."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import struct

from menu_plan import Registry,descriptor,lint,PlanError
from elf_contract import ELF,EvidenceError,replay

# Why needed: checks the intended registration plan and reviewed code evidence
# against the supplied corpus before any separate rewrite step is run.


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('extracted_root',type=Path)
    p.add_argument('proposal',type=Path)
    p.add_argument('new_report',type=Path)
    a=p.parse_args()
    root=a.extracted_root.resolve()
    here=Path(__file__).resolve().parent
    data=(root/'res/X2/__system/hsinchuReg.xdb').read_bytes()
    proposal=json.loads(a.proposal.read_text(encoding='utf-8'))
    manifest=json.loads((here/'menu-contract.json').read_text(encoding='utf-8'))
    baseline=Registry(data)
    plan=lint(data,proposal)
    assert len(baseline.records)==669
    assert (plan['expected_ready_before'],plan['expected_ready_after'])==(16,13)
    contract=replay(root,manifest)
    cases=[]
    def rejected(label,action,expected):
        try:
            action()
        except expected as exc:
            cases.append(dict(case=label,rejected=True,reason=str(exc)))
        else:
            raise RuntimeError('not rejected: '+label)
    rejected('truncated-xDb',lambda:Registry(data[:-1]),PlanError)
    bad=bytearray(data)
    bad[0x84]^=1
    rejected('stale-root-generation',lambda:Registry(bad),PlanError)
    bad=bytearray(data)
    struct.pack_into('<I',bad,0x80+0x18,0xa0)
    rejected('cyclic-key-tree',lambda:Registry(bad),PlanError)
    bad=bytearray(data)
    value=next(int(r['value_node_id'],0) for r in baseline.records if r['value_node_id'] and
               baseline.u32(baseline.location(int(r['value_node_id'],0))))
    struct.pack_into('<I',bad,baseline.location(value),value)
    rejected('cyclic-string-extension',lambda:Registry(bad),PlanError)
    for label,changes in [('omit-Video',dict(omit_registrations=['/system/xMB/plugin/08'])),
                          ('new-registration',dict(omit_registrations=['/system/xMB/plugin/99'])),
                          ('duplicate-omission',dict(omit_registrations=['/system/xMB/plugin/50']*2)),
                          ('explicit-retention-conflict',dict(omit_registrations=['/system/xMB/plugin/50'],
                              explicitly_retain=['/system/xMB/plugin/50']))]:
        rejected(label,lambda changes=changes:lint(data,changes),PlanError)
    badplan=copy.deepcopy(proposal)
    badplan['omit_registrations'][0]['file_offset']+=64
    rejected('stale-physical-locator',lambda:lint(data,badplan),PlanError)
    for option in ('wait=-1','wait=2','wait=1;wait=1','wait=1junk','wait=4294967296'):
        rejected('ambiguous-option-'+option,lambda option=option:descriptor('pack:example;;'+option,True),PlanError)
    zero=descriptor('pack:example;;wait=0',True)
    assert zero['resource']=='pack:example' and zero['wait']==0
    elf=ELF((root/'usr/local/lib/libX2.so').read_bytes())
    rejected('truncated-ELF-header',lambda:ELF(elf.data[:51]),EvidenceError)
    rejected('outside-ELF-address',lambda:elf.word(0xffffffff),EvidenceError)
    wrong=copy.deepcopy(manifest)
    wrong['artifacts'][0]['sha256']='0'*64
    rejected('wrong-artifact-identity',lambda:replay(root,wrong),EvidenceError)
    claim=dict(id='wrong-branch-target',kind='branch',address='0x22db7c',symbol='xApp_Queue',link=True)
    rejected('wrong-reviewed-call-target',lambda:elf.verify(claim),EvidenceError)
    wrong=copy.deepcopy(manifest)
    wrong['artifacts'][0]['path']='../escape.so'
    rejected('artifact-root-escape',lambda:replay(root,wrong),EvidenceError)
    result=dict(result='PASS',registry_sha256=hashlib.sha256(data).hexdigest(),registry_nodes=len(baseline.records),
                logical_plan=plan,contract_artifacts=len(contract['artifacts']),
                reviewed_anchor_checks=sum(len(x['claims']) for x in contract['artifacts']),
                rejected_cases=cases,zero_wait_retains_resource=True,
                execution='host tools only; no firmware or player execution')
    with a.new_report.open('x',encoding='utf-8') as f:
        json.dump(result,f,indent=2)
        f.write('\n')
    print(json.dumps(dict(result='PASS',registry_nodes=len(baseline.records),
                          anchors=result['reviewed_anchor_checks'],rejected_cases=len(cases))))


if __name__=='__main__':
    main()

