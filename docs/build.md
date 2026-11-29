# Build and validation

The portable entry point is `build.py`. It uses the exact original Sony M07.R.0631 BIN/ID pair, seven checked file patches, and a payload-free copy of the established CD layout. No prior custom ISO, extracted tree, account credential, or workstation-specific scratch folder is required.

## Prerequisites

- Python 3.11 or later on a little-endian host.
- The original `MSB07-FW.BIN` and `MSB07-FW.ID` from `UPDATA_M07R0631.ZIP`, obtained separately. Input hashes must match [profile.json](../profiles/bdp-s580-m07-r0631/profile.json).
- A libarchive `tar` with ISO support. Windows' tested `tar.exe` worked; GNU tar alone is not the same reader.
- An installed libdeflate shared library for slots that cannot fit with zlib alone. Supply its path using `--libdeflate`; the project does not bundle the library.
- Optional but recommended: 7-Zip for a second ISO readback.

The tools use Python's standard library. The tested rebuild environment is Windows with Python 3.13, libarchive tar, 7-Zip, and the locally installed libdeflate DLL. Other hosts and compressor builds are not hardware-validated here.

## Rebuild

Place the two original files in the ignored `firmware/` directory. From the repository root:

```powershell
python build.py --bin firmware/MSB07-FW.BIN --id firmware/MSB07-FW.ID --output dist/rebuilt-0635 --libdeflate "C:/path/to/libdeflate.dll" --tar tar.exe --sevenzip "C:/Program Files/7-Zip/7z.exe"
```

Use an actual installed library path. The output must not already exist. The builder writes to a temporary staging directory and publishes the output directory only after its checks pass. It never connects to a player, burns a disc, or installs firmware.

The result contains the ISO, BIN, ID, `SHA256SUMS`, and `build-validation.json`. Compare `byte_identical_to_reference_iso` with the supplied release. Compressor-version differences can change encoded bytes; the report distinguishes exact ISO reproduction from decoded-content and layout checks. Do not silently substitute a different build for an existing release hash.

The new source-only build entry point reproduced the supplied 0635 ISO byte-for-byte on the local test host. The [reproduction report](../releases/0635/reproduction-check.json) records Python 3.13.7, zlib 1.3.1, both ISO readers, and the matching SHA-256.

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
