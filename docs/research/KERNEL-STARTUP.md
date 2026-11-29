> Historical static analysis; not a player boot trace. See [current status](../../README.md).

# Kernel startup analysis

Read-only local byte analysis of `kernel-expanded-443c.bin`; no target code execution or device access.

## Recovered symbol table

Recovered all 20,943 kallsyms records. The addresses table starts at file offset 2,677,376 (0x28da80); the monotonic address range starts at 0xc0008000. The symbol count is stored at file offset 2,761,152; compressed names begin at 2,761,168. All marker offsets for every 256th name match the parsed name stream. All 256 token-table offsets match the token-index array, and every expanded symbol name passes an identifier character check. The resulting base is 0xc0008000.

Files: `kallsyms.json`, `kallsyms.txt`, `kallsyms-startup.json`. Script: `../kernel_kallsyms.py`. These are analyst-derived static facts, not REA Evidence.

## Startup and initrd paths

| Symbol | Address | File offset |
|---|---|---|
| kernel_init | 0xc0008394 | 0x394 |
| prepare_namespace | 0xc00090f4 | 0x10f4 |
| rd_load_image | 0xc000a5e4 | 0x25e4 |
| initrd_load | 0xc000b584 | 0x3584 |
| do_linuxrc | 0xc000b8b4 | 0x38b4 |
| T.464 (compiler-cloned routine) | 0xc000c3a4 | 0x43a4 |
| populate_rootfs | 0xc000d0dc | 0x50dc |

ARM direct-call instruction decoding identifies candidate edges from kernel_init to prepare_namespace, prepare_namespace to initrd_load, and initrd_load to rd_load_image. initrd_load has literal references to `/initrd.image`, `/dev/root.old`, `/old`, `/root`, and `/linuxrc`, together with calls for mounting, chroot, kernel-thread creation and waiting. These are conditional static paths; no actual boot has been observed.

populate_rootfs has references to initrd_start/initrd_end and the embedded initramfs; both are passed along static call sites to T.464. That routine contains gzip-header checks, calls to BIM_GETHWSemaphore/BIM_ReleaseHWSemaphore and flush_window, and literal references to GRAPH_BASE and hardware model constants 0x8531, 0x8533, 0x8550, 0x8554 and 0x8552. This is strong static evidence for hardware-assisted decompression in the initramfs processing path, but does not decode the separately opaque update payload.

The kernel's embedded initramfs is a valid 134-byte gzip at file range 0x16e40..0x16ec6. It expands to 512 bytes of newc CPIO containing only `/dev`, `/dev/console`, `/root`, and the trailer. It contains no startup scripts or applications. The separately packaged 5,770,768-byte initrd must therefore be resolved elsewhere to recover the user's startup scripts.

Capstone disassembly corroborates the header processing in T.464: c000c61c compares the first byte against 0x1f; c000c62c/c630 accepts the second byte 0x9e or 0x8b; c000c650 checks compression method 8. c000c684 tests gzip flag 0x20 and branches to the `Input is encrypted` error path. It is not evidence that Sony's update initrd is decrypted by that kernel path. No decryption operation was identified before those format checks in the inspected routine.

At c000d0fc, populate_rootfs stores byte 1 to `_ucInitRamfsDecomByInflateHW` (0xc0337f50, also addressed as crc structure base + 0x41c). It calls T.464 for the embedded gzip at c000d100, then for external initrd at c000d148. The same mode flag remains set. Reads of this flag in T.464 influence the hardware base and output mode; it is not an encryption indication. The external update initrd would therefore require an earlier transformation to pass the inspected kernel's gzip/CPIO format checks. Whether the bootloader performs exactly that transformation remains for the parent analysis.

## Encryption-related hooks

register_decrypt_function at 0xc01b9bf4 stores its argument to fwDecrypt at 0xc0359148. register_encrypt_function at 0xc01b9c10 stores its argument to fwEncrypt at 0xc035914c. These are simple callback registration wrappers, not recovered key schedules. No regular-file module in the extracted normal filesystem contains either registration symbol in its ASCII symbol strings.

The kernel contains ordinary software AES and DES symbols and a separate NAND driver error `decrypt size is too large`. Those facts do not identify the algorithm, key, or transformation used for the opaque firmware initrd. The callbacks may support NAND/application operations independently of boot-time update decoding.

## Limits

`startup-calls-literals.json` records direct ARM BL instructions and PC-relative LDR literal candidates in selected symbol ranges. It is not a full control-flow graph, and scans can include literal-pool data. Exact instruction values, sites, targets and string references remain available for corroboration. Capstone disassemblies for the principal functions are saved in `*-arm.txt`; the final literal pools should not be interpreted as instructions. Actual mount order and optional app autostart behavior are not established by kernel code alone. No decryption key or initrd filesystem was recovered in this subtask.

`exported-symbols.json` is an early heuristic scan and includes false positives where adjacent kallsyms string pointers resemble export pairs. Use the fully validated kallsyms files instead.
