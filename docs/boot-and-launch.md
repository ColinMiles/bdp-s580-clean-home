# Boot, mounting, and optional application launch

The project has recovered useful static evidence, but not a complete observed boot sequence. This distinction matters: removing a visible service icon does not demonstrate a faster startup.

## Established offline

The kernel analysis recovered 20,943 kallsyms records with internal consistency checks. The embedded initramfs is a small gzip/CPIO archive containing directory/device scaffolding and no startup scripts. It does not explain the full player startup.

The separately packaged external initrd is opaque in the inspected update. The U-Boot analysis establishes a prior-stage handoff structure, selection of initrd address/length, and construction of Linux boot arguments. It also finds a fallback NAND-read route. Padding-like bytes and callback names do not identify a decryption algorithm or key.

Consequently, the actual early transformation, mount sequence, and startup shell scripts remain unresolved. The firmware experiments leave these components unchanged.

## Native initialization differs from external process launch

The `bdpprog` traces distinguish native application registration and synchronous start from later resume behavior. Some optional native application threads initialize during a shared startup branch. Later browser, Vudu, and Skype paths can reach separate payload launches. Shared playback initialization occurs nearby, so disabling a broad branch would not be justified.

The investigation identified candidate feature-specific registration/start gates and additional direct or indirect routes. Those candidate native gates are research findings, not delivered 0635 patches. The player executable is unchanged by the current experiment.

## What remains to prove

- The external initrd's actual transformation and extracted startup scripts.
- Which bootloader branch the physical unit takes and the resulting mounts.
- Which optional initializers execute, how long they take, and whether they affect memory use.
- Closure of relevant alternate launch routes with correct callback/readiness completion.
- Controlled before/after cold-boot and disc-loading timings.

Detailed evidence: [kernel startup](research/KERNEL-STARTUP.md), [bootloader handoff](research/BOOTLOADER-HANDOFF.md), [native launch](research/NATIVE-LAUNCH.md), and [indirect routes](research/INDIRECT-ROUTES.md).
