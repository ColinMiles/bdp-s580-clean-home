"""Unit tests for build helpers, including rejection of unsafe patch inputs.

Why needed: checks hash, bounds, and image-template guards on small fixtures so
bad inputs fail before a full firmware build is attempted.
"""
import base64
import copy
import json
from pathlib import Path
import sys
import unittest
import zlib

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build
from squashfs31 import ImageError


class PatchTests(unittest.TestCase):
    def setUp(self):
        self.original = b'0123456789'
        self.patched = b'01AB456789'
        self.patch = dict(path='fixture', bytes=10, source_sha256=build.sha(self.original),
                          target_sha256=build.sha(self.patched), edits=[dict(offset=2,before=b'23'.hex(),after=b'AB'.hex())])

    def test_patch_and_wrong_source(self):
        self.assertEqual(build.apply_edits(self.original,self.patch),self.patched)
        with self.assertRaises(ImageError): build.apply_edits(b'wrong data',self.patch)

    def test_bad_range_preimage_length_overlap_output(self):
        mutations = [
            lambda p: p['edits'][0].update(offset=-1),
            lambda p: p['edits'][0].update(offset=10),
            lambda p: p['edits'][0].update(before='ffff'),
            lambda p: p['edits'][0].update(after='ff'),
            lambda p: p['edits'].append(dict(p['edits'][0])),
            lambda p: p.update(target_sha256='0'*64),
        ]
        for mutate in mutations:
            p = copy.deepcopy(self.patch)
            mutate(p)
            with self.assertRaises(ImageError): build.apply_edits(self.original,p)

    def test_published_patch_profile(self):
        profile = build.read_json(build.PROFILE_DIR/'patches-0635.json')
        self.assertEqual(len(profile['files']),7)
        self.assertEqual(len({p['path'] for p in profile['files']}),7)
        for patch in profile['files']:
            end = 0
            for e in patch['edits']:
                a,b = bytes.fromhex(e['before']),bytes.fromhex(e['after'])
                self.assertEqual(len(a),len(b))
                self.assertGreater(len(a),0)
                self.assertGreaterEqual(e['offset'],end)
                end = e['offset']+len(a)
                self.assertLessEqual(end,patch['bytes'])


class IsoTemplateTests(unittest.TestCase):
    def setUp(self):
        self.blank = b'METADATA'+bytes(6144-8)
        self.layout = dict(bytes=6144,metadata_sha256=build.sha(self.blank),
            metadata_blocks=[dict(offset=0,zlib_base64=base64.b64encode(zlib.compress(self.blank[:2048])).decode())],
            members={'BIN':dict(offset=2048,size=3),'ID':dict(offset=4096,size=2)})
        self.members = {'BIN':b'ABC','ID':b'ID'}

    def test_correct_extents(self):
        b=build.make_iso(self.layout,self.members)
        self.assertEqual(len(b),6144)
        self.assertEqual(b[:2048],self.blank[:2048])
        self.assertEqual(b[2048:2051],b'ABC')
        self.assertEqual(b[4096:4098],b'ID')

    def test_reject_metadata_overwrite_overlap_and_changed_layout(self):
        mutations = [
            lambda p:p['members']['BIN'].update(offset=0),
            lambda p:p['members']['ID'].update(offset=2048),
            lambda p:p.update(metadata_sha256='0'*64),
            lambda p:p['metadata_blocks'].append(dict(p['metadata_blocks'][0])),
        ]
        for mutate in mutations:
            p=copy.deepcopy(self.layout);mutate(p)
            with self.assertRaises(ImageError):build.make_iso(p,self.members)


if __name__ == '__main__':
    unittest.main()

