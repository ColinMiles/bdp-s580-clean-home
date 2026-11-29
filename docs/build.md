# Build and validation

`build.py` rebuilds the M07.R.0635 test CD from the original Sony M07.R.0631 firmware pair and the checked edits in `profiles/`. It does not need a previous custom ISO or an extracted firmware tree. It produces files only on the computer running the build; it does not burn a CD or install anything on a player.

## Before you run it

Required inputs and programs:

1. **Original Sony firmware files:** extract `MSB07-FW.BIN` and `MSB07-FW.ID` from Sony's `UPDATA_M07R0631.ZIP`. The two files are not included in this source repository. Their SHA-256 hashes must match `profiles/bdp-s580-m07-r0631/profile.json`; the builder stops if either differs.
2. **Python 3.11 or newer**, on a little-endian computer. No pip packages are needed; the Python code uses the standard library.
3. **A libarchive `tar` executable that can read ISO images.** This is used to read and verify the finished disc image. The Windows `tar.exe` included with the tested system worked. GNU tar by itself may not support this ISO format.
4. **libdeflate installed on the computer.** Some changed compressed blocks only fit their original fixed-size slots with this compressor. Pass the full path to its shared library with `--libdeflate`. The project does not include or install libdeflate.

Optional: **7-Zip** for an independent second ISO extraction check. Pass its executable path with `--sevenzip`. The verified local build used Windows, Python 3.13.7, zlib 1.3.1, libarchive tar, libdeflate, and 7-Zip. Other operating systems or compressor versions may produce a different ISO hash; those combinations have not been checked on the player.

## Build command

Put the original pair in a local folder (the repository's `firmware/` folder is ignored by Git), then run this from the repository root in PowerShell:

```powershell
python build.py `
  --bin firmware/MSB07-FW.BIN `
  --id firmware/MSB07-FW.ID `
  --output dist/rebuilt-0635 `
  --libdeflate "C:/path/to/libdeflate.dll" `
  --tar tar.exe `
  --sevenzip "C:/Program Files/7-Zip/7z.exe"
```

Replace the libdeflate and 7-Zip example paths with the paths on your computer. If you do not have 7-Zip, omit the `--sevenzip` line. `--output` must name a directory that does not already exist; choose another new directory for a repeat build. Nothing is written over an existing build.

## What the command creates

After every check succeeds, the output directory contains:

| File | Purpose |
|---|---|
| `BDP-S580-clean-home-0635-experimental.iso` | Complete CD image; this is the image to select in CD-burning software if you later choose to test it |
| `MSB07-FW.BIN` | Updated firmware payload also stored inside the ISO |
| `MSB07-FW.ID` | Matching ID/checksum payload also stored inside the ISO |
| `build-validation.json` | Build details, hashes, filesystem checks, and ISO reader results |
| `SHA256SUMS` | SHA-256 checksums for the generated files |

The expected package version encoded in the update is `M07.R.0635`. The player's compiled System Information text is expected to continue displaying `M07.R.0631`.

## Validation performed by the build

The builder checks the source pair's hashes and known envelope fields; applies each byte edit only to its expected original bytes; validates the PRML and xDb structures; rebuilds the SquashFS blocks in their original slots; and independently compares all 2,084 filesystem entries, including 1,816 regular files. It preserves file lengths, partition boundaries, and filesystem metadata, then updates the observed inner and outer checksums. It also reconstructs the original ISO layout, reads the ISO and payloads back with `tar`, and, when supplied, extracts them with 7-Zip too.

The source-only build reproduced the supplied 0635 ISO byte-for-byte on the local test computer. The [reproduction report](../releases/0635/reproduction-check.json) records the tool versions and matching ISO SHA-256. A different compressor can produce a valid rebuilt image with a different hash, so compare the report and run the readback checks instead of assuming every machine will create identical bytes.

These are offline file checks. They do not prove that another player will accept the image, that installation can be recovered if it fails, or that the 0635 interface and playback work on hardware.

## What the builder checks

1. Full source hashes, envelope round-trip, original header agreement, and known stock integrity fields.
2. Every patch's input file hash, old bytes, non-overlapping ranges, output length, and expected output hash.
3. Physical xDb structure, required Music/Video/Settings registrations, and expected readiness count of five.
4. PRML decode/re-encode identity for changed resources.
5. Fixed-size compressed-slot rebuild, every regular file, and preserved inode/table/partition metadata.
6. Independent SquashFS inventory of both stock and rebuilt images, with only the seven approved logical file changes.
7. Updated inner/outer XOR fields and no container edits outside the version, normal filesystem, and inner checksum.
8. Original ISO metadata/extents, exact root filenames, and tar readback; 7-Zip readback when requested.

These checks demonstrate properties of the built files, not device recovery or runtime behavior.

## Firmware-free tests

```sh
python -m unittest discover -s tests -v
python tools/test_tools.py
python scripts/check_project.py
```

CI runs the firmware-free checks. It does not download Sony firmware or claim to test a player. The local full-build result is recorded separately in the release folder.

## Lower-level research tools

`tools/tool.py` exposes PRML and fixed-layout SquashFS operations. `menu_plan.py`, `xdb_rewrite.py`, and `elf_contract.py` support registration and evidence work. Their original staged investigations are preserved under `docs/research`; old scratch commands and pre-installation status statements are historical.

