> Historical research note. Status and commands describe the original investigation stage; see [current project status](../../README.md) and [current build instructions](../build.md). Local scratch references may not be included.

# Sony BDP-S580: PRML and fixed-layout SquashFS rebuilding

The later physical validation report verifies a real rewrite of the four xDb
entries inside the original partition layout. [Physical validation report](<original-workspace>/outputs/sony-bdp-s580-physical-validation.md)

Built and validated an offline Python toolkit against the supplied M07.R.0631
firmware. It can read/write the compiled PRML resources and rebuild the normal
SquashFS partition with same-length file replacements while preserving its
physical layout. No player access, firmware execution or installation occurred.

The deliverable is `sony-firmware-tools.zip`; its README contains commands for
preparing fresh inputs, editing PRML, rebuilding SquashFS and reproducing the
validation. The extracted tool directory is also available beside this report.

## Validation results

| Check | Result |
|---|---|
| PRML byte-identical decode/encode | 389/389 resources |
| Structural PRML edits with regenerated flags/allocation | 389/389 resources |
| Filesystem hierarchy | 2,084 entries: 1,816 regular files, 67 directories, 201 symlinks |
| Original regular-file contents | All 1,816 matched the earlier separate reader's hashes and extracted files |
| Compressed streams | 1,243 data/fragment slots and 19 metadata slots checked |
| Physical data slots / fragment entries | 1,270 / 172 |
| Preservation rebuild | Entire partition byte-identical |
| Changed-image trials | Shared-fragment PRML, full compressed block, uncompressed block |
| Separate-reader validation | All 1,816 regular files checked for each of the three edited images |
| Negative integration cases | 10/10 rejected |
| Format tests | 7 passing test methods, including 1,989 exact-size DEFLATE cases |
| Original BIN/ID reconstruction | Byte-identical; known envelope checks pass |
| Fresh preparation and CLI | Passed; prepared baseline matches all 2,084 prior metadata records; CLI output matches API output |

Validation used Python 3.12.14 and zlib 1.3.2. The separate readback used the
previous local SquashFS implementation, cross-checked with upstream 3.x format
definitions. A Linux kernel mount or upstream `unsquashfs` binary was not run.

## PRML format and writer

The codec preserves tree order, root siblings, ordered attributes, duplicate
attribute names and UTF-8 strings. It derives the child/sibling/attribute flags,
alignment and the expanded DOM allocation size rather than carrying stale
header values through an edit. It supports structural additions/removals and
longer values, subject to the stricter filesystem replacement limits below.

The expanded-size calculation agrees with every original resource and the
reviewed libX2 decompressor. Decoder checks reject unknown flags, truncation,
invalid UTF-8, nonzero padding, impossible trees and allocation mismatch. This
is an implementation of the observed Sony profile, not a general XML compiler.

## SquashFS constraints and preservation

The filesystem is little-endian SquashFS **3.1**, with 131,072-byte blocks. A
newly resolved Sony detail is a **LE32 decoded-length trailer after each zlib
stream**, included in the stored slot length. Standard zlib decompression alone
silently ignores this trailer. The toolkit explicitly validates it and zlib's
Adler32, and independently walks the DEFLATE block structure.

Changed file data is rebuilt within the exact original compressed slots. The
writer tries zlib compression parameters and, when needed, inserts valid empty
DEFLATE blocks inside the stream to occupy the exact slot length. It does not
append unchecked junk after Adler32. The Sony length trailer remains correct.
No-fit edits fail before writing an output image.

The writer preserves these values and bytes:

- Partition length **64,466,944**, filesystem `bytes_used` **64,465,490**, and
  all **1,454 trailing bytes**.
- Superblock, including legacy/opaque fields; every table location and length;
  root/inode references, inode numbers and data/fragment offsets.
- All inode/directory/fragment/export lookup/UID/GID table bytes, permissions,
  timestamps, ownership, directory ordering, long-directory indices and symlink
  targets. Symlinks are never materialized on Windows.
- Every file length, compressed slot length, neighboring fragment slice and
  unrequested file's contents.

Files cannot be added, deleted, resized or relocated through this builder.
Metadata changes and sparse-block allocation are rejected. This intentionally
restricts the workflow while relocation behavior is unknown; it does not
implement a fresh-layout `mksquashfs` build.

The trial PRML change was `main.prml`'s `timing_bar` value from `0` to `1`, solely
to exercise the codec and shared-fragment writer. Other trials zeroed one block
in scratch copies of `bin/irrecord` and Skype's payload. These are validation
fixtures, not usable disc-only firmware changes; the fixtures remain under
`work`, outside the deliverable ZIP.

## Nested integrity and package boundary

The no-change filesystem was reinserted at its original decoded BIN location
**13,820,700**. Partition IDs 17 and 20 alias this same physical source region;
neither alias nor either partition table was moved or resized.

The exact no-change BIN/ID reconstruction verifies the substitution permutation,
encoded-BIN XOR8 stored in the ID, inner-container XOR4, and uImage header/data
CRC32. The full-byte equality also preserves every component record, opaque
field and payload. Original BIN SHA-256:

`8a5e4be7dcbe80458b159371274a9d11551e0111c6cb89295aebdb69e220b093`

Opaque fields are preserved rather than claimed to be decoded or authenticated.
The protected `rootfs_enc_it` and other component-level integrity behavior remain
unresolved. Therefore the envelope reconstruction function **rejects a changed
filesystem**, even one that passes all local SquashFS checks. No modified
BIN/ID package is emitted, and XOR success is not treated as proof of update
acceptance or cryptographic authenticity.

The ten negative integration cases cover file growth, new files, symlink writes,
conflicting alias edits, changes to an unrequested aliased file, wrong filesystem
version, an invalid inode-table location, damaged Sony length and Adler32 fields,
and attempted changed-filesystem package insertion. The CLI also rejects output
overwrite. Separate format tests cover truncated/invalid PRML and compressed
streams, structural edits, incompressible data and exact slot lengths.

## Remaining limits

The tools establish a reproducible host-side resource rebuild path within the
original layout. Player compatibility with rewritten streams, startup/menu
behavior, update acceptance, recovery and speed improvements remain untested.
No online app was removed or disabled on the player.

The updated menu registration/follow-up reports now resolve the registry
consumer, `wait=1` count/completion contract and named native launch bypasses
statically. The toolkit includes read-only plan/evidence checks for those paths.
A tested physical xDb writer, complete indirect reachability, update acceptance
and player validation remain separate from these format checks. The opaque
early initrd also remains unresolved.

Source code, test logs, per-resource checks, block inventories and envelope
records are included in the toolkit's `validation` directory, with SHA-256
checksums in `MANIFEST.json`. Firmware images and application payloads are
excluded from the ZIP.
