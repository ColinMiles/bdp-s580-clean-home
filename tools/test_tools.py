"""Format/negative tests that do not need the copyrighted firmware corpus."""
# Why needed: exercises format handling and malformed-input rejection without
# requiring Sony firmware files or creating modified firmware artifacts.
import copy
import random
import struct
import unittest
import zlib

import prml
import deflate_slots as ds
from squashfs31 import inflate_sony, ImageError


class PrmlTests(unittest.TestCase):
    def setUp(self):
        self.doc = dict(format='sony-prml-observed-v1',roots=[dict(tag='Main',attrs=[['name','日本語'],['name','duplicate']],children=[
            dict(tag='Child',attrs=[],children=[]),dict(tag='Other',attrs=[['empty','']],children=[])]),
            dict(tag='Second',attrs=[],children=[],attribute_table=True)])

    def test_roundtrip_and_order(self):
        data = prml.encode(self.doc)
        self.assertEqual(prml.decode(data),self.doc)
        self.assertEqual(prml.encode(prml.decode(data)),data)

    def test_structural_edit_and_allocation(self):
        before = prml.encode(self.doc)
        edited = copy.deepcopy(self.doc)
        edited['roots'][0]['children'].pop(0)
        edited['roots'][0]['attrs'].append(['long_key','a longer value'])
        edited['roots'].append(dict(tag='NewElement',attrs=[],children=[]))
        after = prml.encode(edited)
        self.assertNotEqual(before,after)
        self.assertEqual(prml.decode(after),edited)
        self.assertNotEqual(before[4:8],after[4:8])

    def test_all_truncations_and_extra_bytes(self):
        data = prml.encode(self.doc)
        for end in range(len(data)):
            with self.subTest(end=end), self.assertRaises(prml.FormatError):
                prml.decode(data[:end])
        with self.assertRaises(prml.FormatError):
            prml.decode(data + bytes(4))

    def test_header_and_tree_errors(self):
        data = prml.encode(self.doc)
        for offset in (0,4,8,12):
            bad = bytearray(data)
            bad[offset] ^= 0x80
            with self.subTest(offset=offset), self.assertRaises(prml.FormatError):
                prml.decode(bytes(bad))
        for value in ('bad\0tag','',None,'bad tag'):
            doc = copy.deepcopy(self.doc)
            doc['roots'][0]['tag'] = value
            with self.assertRaises(prml.FormatError):
                prml.encode(doc)
        doc = copy.deepcopy(self.doc)
        doc['roots'][0]['attrs'].append(['bad','nul\0value'])
        with self.assertRaises(prml.FormatError):
            prml.encode(doc)
        doc = copy.deepcopy(self.doc)
        doc['roots'][0]['children'].append(doc['roots'][0])
        with self.assertRaises(prml.FormatError):
            prml.encode(doc)


class DeflateTests(unittest.TestCase):
    def test_exact_slots_all_deflate_types(self):
        rng = random.Random(7)
        cases = [b'',b'a',b'abc'*500,bytes(rng.randrange(256) for _ in range(4000)),bytes(range(256))*50]
        fits = 0
        for plain in cases:
            for level in (0,1,6,9):
                encoded = zlib.compress(plain,level)
                self.assertEqual(ds.deflate_end(encoded[2:-4],len(plain))[2],len(plain))
                for extra in range(100):
                    try:
                        result = ds.pad_stream(encoded,len(encoded)+extra,len(plain))
                    except ds.FitError:
                        # Some one-byte increments have no DEFLATE representation.
                        self.assertLess(extra,4)
                        continue
                    self.assertEqual(len(result),len(encoded)+extra)
                    self.assertEqual(ds.inflate(result,len(plain)),plain)
                    self.assertEqual(ds.deflate_end(result[2:-4],len(plain))[2],len(plain))
                    fits += 1
        self.assertGreater(fits,1900)

    def test_stream_and_sony_integrity(self):
        plain = b'length trailer test'*99
        encoded = zlib.compress(plain)
        slot = encoded + struct.pack('<I',len(plain))
        self.assertEqual(inflate_sony(slot,8192),plain)
        for damaged in (slot[:-1],slot[:-4]+struct.pack('<I',len(plain)+1)):
            with self.assertRaises((ds.FitError,ImageError)):
                inflate_sony(damaged,8192)
        bad = bytearray(slot)
        bad[-5] ^= 1
        with self.assertRaises(ds.FitError):
            inflate_sony(bad,8192)
        for damaged in (encoded[:-1],encoded+b'\0',encoded+b'extra'):
            with self.assertRaises(ds.FitError):
                ds.inflate(damaged,8192)
        with self.assertRaises(ds.FitError):
            ds.inflate(encoded,10)

    def test_incompressible_rejection(self):
        rng = random.Random(81)
        plain = bytes(rng.randrange(256) for _ in range(4096))
        with self.assertRaises(ds.FitError):
            ds.compress_exact(plain,100)


if __name__ == '__main__':
    unittest.main(verbosity=2)

