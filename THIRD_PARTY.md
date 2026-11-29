# Attribution and third-party material

- **Sony and bundled component authors:** the original M07.R.0631 firmware, its applications, artwork, fonts, and other payloads are third-party material. A project-code license does not relicense them. Original full firmware is not stored in Git history. The separately staged modified ISO/BIN/ID retains third-party content.
- **Malcolm Stagg / Project BDP:** prior Sony firmware-format research and the inspiration for the topic-oriented write-up. See [Project BDP](https://malcolmstagg.com/bdp-s390.html) and [format/extraction notes](https://malcolmstagg.com/bdp/s390-firmware.html). The byte substitution format/table is treated as interoperability data; this repository does not present Stagg's C++ utilities as newly authored code.
- **SquashFS tools / Phillip Lougher and contributors:** the independent reader's module header identifies `squashfs_compat.h` and `unsquash-3.c` as format references. See [upstream](https://github.com/plougher/squashfs-tools). The Python tooling in this project is the implementation used in this investigation.
- **Python and zlib:** the tools use the installed Python runtime and its standard-library compression support.
- **libdeflate:** optional installed compression library used when zlib cannot fit a changed block in its original slot. See [upstream](https://github.com/ebiggers/libdeflate). No DLL/shared library is bundled.
- **libarchive and 7-Zip:** externally installed ISO readers used for independent readback; neither executable is bundled.

Historical analysis also used disassembly/evidence tooling. The portable build does not require a disassembler or run target ARM code. The narrow xDb interpreter models specific reviewed routines; it is not a general player emulator.
