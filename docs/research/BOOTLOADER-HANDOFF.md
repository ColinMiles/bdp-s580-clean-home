> Historical static analysis; not a player boot trace. See [current status](../../README.md).

# Independent review of U-Boot initrd handoff

Input: `part_1_u-boot.bin`, mapped at 0x07f00000, and parent's `boot-review/u-boot.asm.txt`. Static reading only.

## Established path

1. Main initialization loop 0x07f01034..0x07f01054 walks a null-terminated function-pointer table at 0x07f4b5a0. Its first element is 0x07f1e868.
2. Function 0x07f1e868 reads a structure at 0xc0000400. If its first word is 0xa0b0ead1, it copies 40 bytes into global 0x07f68054. This establishes receipt of a prior-stage handoff structure. It does not reveal where the referenced payloads were produced.
3. Main path directly calls 0x07f1e7ac at 0x07f010cc. That routine prints the handoff fields and selects boot type from structure +8 when the signature matches; otherwise it uses MMIO boot state.
4. On paths reaching 0x07f1e83c, it calls 0x07f1e3d8 to construct Linux bootargs.

The handoff dump strings explicitly label offsets: +0 signature, +4 version, +8 boot type, +0x0c DRAM channel 1, +0x10 DRAM channel 2, +0x14 kernel address, +0x18 initrd address, +0x1c initrd size. The label strings lie in raw U-Boot range 0x41857..0x4192e.

## Handoff branch in bootargs constructor

At 0x07f1e40c signature match branches to 0x07f1e454. That branch loads initrd length from +0x1c and address from +0x18. If length is divisible by 16, it copies the last 16 bytes into a stack buffer using 0x07f00b80, whose body is memcpy-like load/store copying. It tests a nonzero final byte, walks the terminal repeated-byte region, and may subtract that count from the stored length. This is padding stripping compatible with a block-cipher padded payload, but is insufficient to identify a cipher or to prove cryptographic decryption occurred here. The inspected code does not explicitly bound the byte to <=16 before computing the start; avoid claiming a fully validated PKCS#7 parser.

It then builds `root=/dev/ram0 rw initrd=0x%08x,0x%08x` from that address and adjusted length. No decryption or decompression call is visible in this branch. The precise finding is that it consumes bytes already placed in memory by a prior stage.

## Fallback branch

If the handoff signature does not match, 0x07f1e418 calls 0x07f1e368. That helper looks up `initrd_1`, tests it, then tries `initrd_2` if required. It caches the chosen descriptor at handoff-global +0x28.

At 0x07f1e424..0x07f1e434 the constructor loads descriptor size (+0x1c) and NAND position (+0x18), computes a destination below reserved memory, and calls 0x07f20d80. That wrapper calls 0x07f29a1c, consistent with its `nand_read_skip_bad` error string and the bad-block read loop. Its underlying read is dispatched indirectly via a NAND device callback at +0x40. Therefore the top-level fallback does not itself expose a post-read transformation, but the lower NAND callback would need inspection before claiming it returns raw flash bytes.

The fallback builds `root=/dev/ram0 rw initrd=0x%08x,%dM`. Subsequent constructor work appends partition/memory/console arguments and saves bootargs; it does not reveal the normal filesystem mount commands or user application launch sequence.

## Boundaries of conclusion

The normal static U-Boot path contains a verified handoff-structure import and initrd bootarg construction. No installed-player state establishes which branch this unit actually uses. The repeated padding bytes and opaque update payload remain clues, not a recovered decryption algorithm. A preloader, hardware function or NAND callback transformation remains unresolved. No startup shell script has been recovered by this review.
