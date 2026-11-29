> Historical research note. Status and commands describe the original investigation stage; see [current project status](../../README.md) and [current build instructions](../build.md). Local scratch references may not be included.

# BDP-S580 official update, recovery and acceptance boundary

Reviewed 2026-11-18. Read-only local evidence plus Sony documentation. No player access, firmware execution, update attempt, bypass development or force-flash procedure.

## Result

Sony documents ordinary update retry and settings-reset procedures for this model. The available evidence does **not** demonstrate recovery of this particular unit after a modified image prevents startup, nor establish that a rebuilt image will be accepted. A spare official disc is not a demonstrated recovery guarantee. The player presently lacks a connected display; the documented update workflow requires a compatible TV and on-screen confirmation.

## Official model-specific workflow and limits

Sony's US M07.R.0631 page lists BDP-S580 among supported models. It specifies Quick Start Mode Off, a connected television, and either network update or a finalized new CD-R containing MSB07-FW.BIN and MSB07-FW.ID. The ZIP size check is 74,239,477 bytes. The on-screen confirmation precedes updating; FINISH and a subsequent version check mark success. For SYS ERR/VUP NG, Sony says to hold the player's power button until off, restart, and retry the official workflow; persistent failures require support. Following interrupted power, retry the disc workflow. A disc that fails to start should be recreated. An update unfinished beyond 30 minutes should be referred to support. The documented power-plus-eject action removes a stuck disc after FINISH; it is not described as recovery flashing. Sony warns against interrupting installation. These instructions concern the official package, and do not promise modified-image acceptance or recovery from an unbootable system. [Sony US M07.R.0631 update instructions](https://www.sony.com/electronics/support/home-video-blu-ray-disc-players-recorders/bdp-s580/downloads/W0010175)

The operating instructions describe grouped factory-default settings reset and separate personal-information erasure (printed page 25). They do not describe reinstalling firmware as part of those actions. Printed page 28 describes a power-button hold over ten seconds for an unresponsive player, then AC reconnection if still unresponsive, and disc-ejection troubleshooting. These are normal troubleshooting procedures; no bootloader or nonvolatile-image restoration is specified. Do not apply ordinary reset instructions during an active update in contradiction to the update warnings. [Sony BDP-S480/S580/BX58 operating instructions](https://www.sony.com/electronics/support/res/manuals/4285/42859221M.pdf)

The UK model-specific page restricts its package to European-market players. Region applicability must be checked against the unit's label; model name alone does not establish market variant. This research did not establish which regional unit the user owns. Its long-update troubleshooting differs from the US page: follow the matching region's current instructions rather than mixing the two. [Sony UK M07.R.0631 page](https://www.sony.co.uk/electronics/support/home-video-blu-ray-disc-players-recorders/bdp-s580/downloads/00014566)

## Independently visible local checks

The existing envelope validation reports exact decode/re-encode reproduction, outer eight-byte XOR/ID agreement, inner four-byte XOR agreement, and valid kernel uImage header/data CRC32. These establish the inspected package's consistency. They are host-side checks, not observations of the device updater's acceptance sequence. Baseline source identities are recorded in recovery-evidence.json and the existing prepared-validation/envelope-check.json.

Two bounded bootloader observations can be reproduced from original bytes:

* At VA 0x07f1fad8 a helper reads a 64-byte NAND header (call at 0x07f1faf4); a read failure exits. It next compares the byte-swapped magic to 0x27051956 (0x07f1fb20..0x07f1fb28). On match, it saves then zeroes header word +4, calls the checksum routine at 0x07f1fb4c, and compares the result with the saved byte-swapped field at 0x07f1fb68. Failure reports a header checksum error; success continues toward a constructed boot command. This is a **boot image header check**, not proof of the downloaded update's full acceptance policy. The current evidence does not independently name the checksum callee; local uImage parsing separately confirms CRC32 fields.
* At VA 0x07f1805c a helper scans near the end of an image for paired marker words, computes wordwise XOR (0x07f180d4..0x07f180e4), compares it to the stored word (0x07f180fc..0x07f18100), and returns -1 on mismatch (0x07f18140). When no marker is found it follows a different return path. No direct caller to this exact helper was found in the existing whole bootloader disassembly. This demonstrates a checksum implementation, but does not place it in an exhaustive acceptance order or show that every update route invokes it.

Duplicate kernel/rootfs partition entries and bootloader upgrade-related strings do not, by themselves, prove a working A/B rollback, an accessible recovery console, or recovery from all failed writes. No such mechanism has been exercised or established here. No vendor signing key, complete signature-verification path, complete version/model rejection sequence, or verified rollback policy has been recovered by this scoped review. Absence of that evidence is not evidence of absent protection.

## What is actually demonstrated

| Question | Evidence status |
|---|---|
| Official package internally consistent | Demonstrated offline against local original bytes |
| Ordinary Sony update/retry procedure for BDP-S580 | Documented by Sony; not performed on this unit |
| Settings reset restores stock firmware | Not documented or demonstrated |
| Same-version reinstallation, downgrade or modified-image installation | Not established by the inspected official instructions or local traces |
| Device accepts a rebuilt registry/filesystem/container | Not tested; host rebuild checks do not establish this |
| Recovery after a modified image prevents startup | Not established for this unit |
| Official update still obtainable online by the player | Not tested; support-page availability does not prove the device endpoint works |

For the proposed disc-only work, keep the updater and original package intact. The concrete next validation gap is a model/market-matched, demonstrably available restoration route and actual unit state, followed separately by acceptance evidence. No installation should be represented as ready merely because the parser/rebuilder succeeds.

## Reproduction and research boundary

Run recovery_evidence.py with the existing local Python and Capstone environment to reproduce source hashes and the two small disassembly excerpts. All addresses use the independently established U-Boot base 0x07f00000. The source `.bin`, prior static trace and prepared-validation reports remain unchanged.

Only Sony-hosted model documentation was used for procedural claims. Search results also exposed third-party downgrade and service material; none was used to supply operational instructions or establish recovery. Some Sony generic troubleshooting article bodies failed to fetch, so their search snippets were not used as evidence. This is a bounded documentation and static-evidence review, not an exhaustive audit of the firmware updater.
