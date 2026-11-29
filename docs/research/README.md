> Historical research note. Status and commands describe the original investigation stage; see [current project status](../../README.md) and [current build instructions](../build.md). Local scratch references may not be included.

# Sony M07 offline resource tools

This toolkit builds and validates the observed PRML and Sony SquashFS 3.1
formats from the supplied BDP-S580 M07.R.0631 firmware. It uses Python's standard
library, without downloading tools, running firmware or accessing the player.

**The SquashFS builder preserves the existing physical layout. It is not a
general `mksquashfs` replacement. No modified update package is produced.**

## PRML reader/writer

Run with Python 3.11 or later, from this directory:

```powershell
python tool.py prml-read 'original.prml' 'editable.json'
python tool.py prml-write 'editable.json' 'rewritten.prml'
python test_tools.py
```

The JSON representation keeps root/child order and an ordered list of
`[key, value]` attributes, including duplicate names. Example:

```json
{
  "format": "sony-prml-observed-v1",
  "roots": [
    {"tag": "Main", "attrs": [["timing_bar", "0"]], "children": []}
  ]
}
```

The writer derives child/sibling flags, UTF-8 strings, four-byte alignment and
the expanded allocation header. It supports adding/removing children and roots,
and changing attribute lengths. Such changes can alter the PRML **file length**;
the fixed-layout filesystem writer accepts only replacements with the original
file length. Arbitrary padding after a PRML document is rejected.

Record layout follows the reviewed libX2 routines `xRODOMdecompressDocument`
(0x32367c), `_xRODOMdecompressElement` (0x322fbc) and
`_xRODOMdecompressAttr` (0x322ddc), and every local resource. Per element:

- Header DWORD = `((28 + align4(UTF8_tag_length + 1)) << 4) | 1`.
- Second DWORD bits 0/1/2 = attribute table / first child / next sibling.
- Tag is NUL terminated, then aligned. Optional attribute count is a LE32,
  followed by NUL-terminated key/value pairs and alignment.
- Expanded allocation starts at 24 and adds element header size,
  `4 * (attribute_count + 2)`, and
  `align4(UTF8_key_length + UTF8_value_length + 10)` for each attribute.

Unknown flags, nonzero alignment bytes, invalid UTF-8, NULs inside strings,
truncation, excessive nesting and allocation mismatch are rejected. This
profile does not implement arbitrary XML text, comments or unobserved PRML
variants. A syntactically valid resource edit is not proof the application
will accept its behavior.

## Fixed-layout SquashFS rebuild

Supply the exact `part_17_rootfs_normal.bin` previously extracted from this
firmware. `part_20` aliases the same physical source range. Example:

```powershell
python tool.py sqfs-inspect 'part_17_rootfs_normal.bin' 'inventory.json'
python tool.py sqfs-rebuild 'part_17_rootfs_normal.bin' 'replacements.json' 'trial.offline.sqfs' 'trial-report.json'
```

`replacements.json` contains local input paths relative to that manifest:

```json
{"replacements": {"res/X2/__system/main.prml": "main.edited.prml"}}
```

Use `{"replacements": {}}` for a byte-identical preservation rebuild. Unchanged
blocks are retained rather than recompressed. A changed file must have exactly
the original byte length and occupy its original decoded slices. The writer:

1. Reads the original inode and directory hierarchy, fragment table, UID/GID
   table and export lookup, checking inode references and physical bounds.
2. Aggregates edits in each shared fragment/full block, retaining neighboring
   bytes. Conflicting alias edits are rejected.
3. Compresses changed data to the **exact original encoded slot length**.
   Zlib level/memory/strategy combinations are tried. If needed, real empty
   DEFLATE blocks are added before the stream end to fill the slot. No junk
   bytes are appended after Adler32. If a whole stream cannot fit, it fails.
4. Preserves the Sony LE32 uncompressed-length trailer following each zlib
   stream. Both Adler32 and that trailer are checked on readback.
5. Reads every regular file again, requiring exact requested contents and no
   other file changes, including aliases sharing storage.

Superblock bytes (including legacy fields), inode records and numbers, table
offsets and contents, permissions, ownership, timestamps, directory order,
symlink targets, fragment offsets, compressed lengths, `bytes_used`, partition
length and trailing partition padding remain byte-identical. This also retains
long-directory indices, without regenerating or relocating them.

The normal partition remains **64,466,944 bytes**, with **64,465,490 filesystem
bytes** and **1,454 trailing bytes**. No file additions/deletions, file growth,
metadata edits, sparse allocation or movement of data are allowed. The writer
rejects unobserved inode types and metadata check-byte variants. Its observed
profile uses little-endian v3.1, zlib and Sony length trailers. It does not
claim general compatibility with every SquashFS 3.x variant.

## Full validation against this investigation

To start from the supplied Sony downloads in a fresh directory:

```powershell
python prepare_corpus.py '<downloads>/UPDATA_M07R0631/MSB07-FW.BIN' '<downloads>/UPDATA_M07R0631/MSB07-FW.ID' '<original-workspace>/work/new-sony-analysis'
python validate_corpus.py '<original-workspace>/work/new-sony-analysis' '<original-workspace>/work/new-sony-validation'
```

Preparation copies the supplied originals and runs the included older reference
reader to create a separate baseline; it does not modify Downloads. Allow about
300 MB for preparation and another 400 MB for validation scratch images.

From the chat workspace, using the existing analysis directory:

```powershell
python outputs/sony-firmware-tools/test_tools.py
python outputs/sony-firmware-tools/validate_corpus.py work/sony-firmware work/sony-firmware/rebuild-review/new-validation
```

The scratch directory must be new. The analysis directory contains the original
BIN/ID copies, substitution table, extracted partition, original extraction,
`sqfs_inventory.json`, and the earlier `sqfs_extract.py` reader. Validation
compares all file hashes/metadata with that independent baseline; round-trips
every PRML and a structural edit to every tree; rebuilds real shared-fragment,
full compressed and uncompressed slots; and reopens all three edited images
using the earlier separate SquashFS reader. Test edits are deliberately confined
to scratch images and are **not a disc-only interface implementation**.

The exact original BIN/ID is also reconstructed after reinserting the no-change
filesystem at its original aliased locations. Substitution roundtrip, encoded
BIN XOR8 in ID, inner XOR4 and uImage header/data CRC32 are checked. The check is
pinned to BIN SHA-256
`8a5e4be7dcbe80458b159371274a9d11551e0111c6cb89295aebdb69e220b093`.
All component records and opaque fields remain unchanged; opaque fields are
**preserved, not claimed to be decoded or cryptographically verified**.

```powershell
python tool.py envelope-check 'MSB07-FW.BIN' 'MSB07-FW.ID' 'hex_substitution_01' 'envelope-report.json'
```

`envelope.reconstruct_unchanged()` refuses any changed filesystem. The opaque
`rootfs_enc_it`, component protection fields, update acceptance and recovery are
still unresolved. A host-valid edited SquashFS does not establish player boot
compatibility, runtime menu behavior, update acceptance or faster startup.
Neither a modified BIN/ID builder nor an installation command is provided.

## Menu registration and native launch analysis

The follow-up resolved the actual registry consumer and ready-count protocol.
`menu_plan.py` now reads xDb directly and checks the logical omission proposal.
It verifies the original 669 key nodes, protects core disc/settings entries,
rejects stale locators/retention conflicts/ambiguous wait values, and derives
the proposed change from 16 queued/waited plugins to 13. It never writes xDb.

Run from the chat workspace, choosing new report paths:

```powershell
python outputs/sony-firmware-tools/menu_plan.py work/sony-firmware/rootfs-extracted/res/X2/__system/hsinchuReg.xdb outputs/sony-bdp-s580-disc-only-proposal.json work/new-menu-plan.json
python outputs/sony-firmware-tools/elf_contract.py work/sony-firmware/rootfs-extracted outputs/sony-firmware-tools/menu-contract.json work/new-menu-contract-check.json
python outputs/sony-firmware-tools/validate_menu.py work/sony-firmware/rootfs-extracted outputs/sony-bdp-s580-disc-only-proposal.json work/new-menu-validation.json
```

`elf_contract.py` uses only the standard library. It replays source-hashed static
anchors: ARM B/BL targets (including tail branches), relocation-resolved interface
slots, PIC string references and reviewed instruction bytes. PLT resolution uses
the actual GOT relocation. It is not a decompiler or a whole-program/runtime
reachability proof. `menu-contract.json` covers the consumer/readiness path and
the traced native registration, app lifecycle, process launch and result-writing
paths. Tests verify all anchors and reject wrong artifacts/targets, malformed
registries and unsafe logical omissions.

The decoded consumer selects system root -2; -3 means the mutable default root.
Database initialization permits model-specific filename substitution, which is
not a runtime fact established by checking the shipped baseline database alone.

Native AMB initialization and launch paths are independent of the XMB registry.
Menu omission therefore needs paired per-feature native init/register/start
suppression and native launch failure guards. Existing CPlayback result wrappers
must remain intact: native start APIs otherwise ignore resume errors and can
return success for a missing agent. `wait=0` still queues a resource and is not a
disable switch. Missing ready notifications can leave the expected count unmet.

`MENU-FOLLOWUP.md` and the main registration report explain these distinctions,
the separate Lfx timer/updater routes, and the remaining physical-edit/runtime
boundaries. `validation/menu-validation.json`, `menu-contract-replay.json` and
`menu-logical-plan.json` contain the recorded checks. This tooling does not
remove payloads, generate a disable patch or contact the player.

## Physical xDb rewrite

`xdb_rewrite.py` creates a standalone 98,304-byte registry from the exact
M07.R.0631 `hsinchuReg.xdb` and `libX2.so` pair. It supports the four reviewed
menu omissions. The tool interprets the shipped `_xDb_Unlink` and
`_xDb_FreeNodeChain` instructions against in-memory blocks. A bounded adapter
supplies node addresses and the allocator threshold. This covers the tree and
allocator mutation, while the player's database-open, transaction, and I/O
behavior still requires device evidence.

```powershell
python outputs/sony-firmware-tools/xdb_rewrite.py work/sony-firmware/rootfs-extracted/res/X2/__system/hsinchuReg.xdb work/sony-firmware/rootfs-extracted/usr/local/lib/libX2.so outputs/sony-bdp-s580-disc-only-proposal.json work/candidate.xdb work/xdb-rewrite.json
```

For the existing `sqfs-rebuild` command, put the following replacement map in
`work/sqfs-xdb-plan.json`.

```json
{"replacements":{"res/X2/__system/hsinchuReg.xdb":"candidate.xdb"}}
```

```powershell
python outputs/sony-firmware-tools/tool.py sqfs-rebuild work/sony-firmware/part_17_rootfs_normal.bin work/sqfs-xdb-plan.json work/candidate.offline.sqfs work/sqfs-xdb-report.json
python outputs/sony-firmware-tools/validate_xdb.py work/sony-firmware outputs/sony-bdp-s580-disc-only-proposal.json work/candidate.offline.sqfs work/xdb-validation
```

The independent readback covered 2,084 filesystem entries and all 1,816
regular files. The xDb was the only file with a different hash. The registry
keeps 665 keys with their original IDs and values. Removed keys and their value
chains contribute 12 reclaimed slots, with the free lists and sibling trees
validated after mutation. The candidate's expected ready count is 13. The
firmware envelope gate remains in effect for a modified partition.

`PHYSICAL-VALIDATION.md`, `INDIRECT-ROUTES.md`, and `UPDATE-RECOVERY.md` report
the latest findings and playback test status.

## Evidence and provenance

- PRML format was inferred from the local corpus and corroborated with static
  ARM analysis of libX2; it is not a published Sony format specification.
- SquashFS field layouts were cross-checked against Phillip Lougher's upstream
  `squashfs_compat.h` and `unsquash-3.c`. These Python tools implement their own
  reader/writer; an upstream Linux `unsquashfs` or kernel mount was not run.
- Outer substitution/checksum interpretation follows Malcolm Stagg's Project
  BDP. The corpus validator uses the existing local `hex_substitution_01`.
- Exact-size streams are verified by zlib and a separate RFC1951 bitstream
  walker. Device-side acceptance of the rebuilt streams remains untested.

Output paths must be new; the CLI never overwrites input files. Large firmware
and scratch image files are excluded from the deliverable ZIP. Saved validation
reports identify the inputs, outputs, tests and limitations.
