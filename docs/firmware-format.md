# Firmware format: the observed M07 profile

All offsets below apply to the exact source pair in [profile.json](../profiles/bdp-s580-m07-r0631/profile.json). Offsets in the container refer to decoded bytes unless stated otherwise. They are not generic offsets for every Sony player.

## Outer container

Sony's supplied files are `MSB07-FW.BIN` and `MSB07-FW.ID`. A byte-substitution permutation encodes the container; this is distinct from the unresolved transformation of the external initrd. The decoded ID contains the opening header plus an integrity field for the encoded BIN.

| Field | Offset | Observed meaning |
|---|---:|---|
| Family identifier | 0x00 | MSB07 |
| Update version | 0x10 | M07.R.0631 in stock; M07.R.0635 in this experiment |
| Date field | 0x20 | Preserved from the original |
| ID checksum | 0x54 | Eight-byte lane XOR of the encoded BIN |
| Declared BIN length | 0x5c | 78,473,564 bytes |
| Component table | 0xa0 | Offset/length pairs |
| Main component entry | 0xe0 / 0xe4 | Offset and length used by this M07 profile |

The original ID is 160 bytes. The builder checks the whole source pair by hash, decodes/re-encodes it exactly, verifies header agreement, and audits the original nested structures before patching.

## Filesystem and partition layout

The normal SquashFS image begins at absolute decoded BIN offset **13,820,700** and occupies **64,466,944 bytes**. Its filesystem reports **64,465,490 bytes used**, leaving 1,454 bytes of trailing partition padding. Partition references 17 and 20 alias this same physical range in the inspected package; this is not proof of an A/B recovery design.

The reader supports the observed little-endian SquashFS **3.1** profile. The inventory contains **2,084 entries**, including **1,816 regular files**. A Sony compressed slot contains a zlib stream followed by a little-endian uncompressed-size trailer. Both are checked.

The fixed-layout writer retains the original superblock, metadata tables, inodes, owners, modes, timestamps, directory ordering, symlink targets, fragment offsets, compressed-slot sizes, and partition padding. Changed files must keep their original length. It does not relocate partitions, add files, or delete payloads.

## Inner integrity

The main component uses an observed four-byte lane-XOR condition. The checksum field is at absolute decoded BIN offset **78,473,552**, between `XoRS` and `SRoX`. After updating the filesystem, the builder adjusts only that field to restore the observed checksum relationship, then re-encodes the BIN and updates the ID's outer checksum.

These are integrity checks. Their success is not a cryptographic signature proof, a complete model of the device's acceptance logic, or a recovery guarantee. The stock audit also checks discovered kernel uImage CRC fields; unchanged components retain their original bytes.

## Update disc

[cd-layout.json](../profiles/bdp-s580-m07-r0631/cd-layout.json) stores the established ISO layout as metadata blocks and member extents. The BIN/ID contents have been zeroed out of that template. Rebuilding inserts the new files at the same extents. Independent ISO readers verify their names and contents.

Earlier Sony format work is documented by [Malcolm Stagg](https://malcolmstagg.com/bdp/s390-firmware.html). The values above are from this project's M07 artifacts, rather than copied M11 offsets.
