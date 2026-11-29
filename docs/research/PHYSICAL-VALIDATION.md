> Historical research note. Status and commands describe the original investigation stage; see [current project status](../../README.md) and [current build instructions](../build.md). Local scratch references may not be included.

# Sony BDP-S580 physical rewrite and validation

The four proposed menu omissions now exist in a rewritten xDb. The database
passed structural checks and fit inside the original fixed-layout SquashFS.
The launch audit also found additional routes outside the XMB menu. Official
update retry procedures are documented, while acceptance of a modified image
and recovery from an unbootable unit remain unverified. Playback results are
pending tests at the physical player.

## Registry and filesystem result

`xdb_rewrite.py` handles the exact M07.R.0631 pair of `hsinchuReg.xdb` and
`libX2.so`, pinned by SHA-256. It removes `/system/xMB/plugin/50` (browser),
`/plugin/53` (Skype), `/plugin/10` (Lfx), and `/system/xMB/category/10`.

The tool interprets 1,318 instructions from `_xDb_Unlink` and
`_xDb_FreeNodeChain` inside a limited Python model. It follows the observed
`xDb_Delete` order by unlinking and freeing the attribute first, then its key.
The adapter supplies the cache's node-address lookup and models the allocator
threshold from `xDb_Open`. The model covers these two routines and excludes
the live cache, file and journal I/O, monitor callbacks, and transaction
commit. A real Open/Find/Iterate run on the player is still pending.

| Check | Result |
|---|---|
| xDb size | 98,304 bytes |
| Keys and values | 669 to 665 keys, 574 to 570 value nodes |
| Free slots | 197 to 209, including four extension slots |
| Byte changes | 125 bytes in database blocks 0 and 1 |
| Remaining key/value records | Original IDs, offsets, and values retained |
| Readiness | 16 to 13 expected notifications |
| Structural verification | Sibling order in affected trees, physical and logical parent links, subtree sizes, red-black properties, per-block allocation and free lists |
| Rejection checks | Five passed, including corrupt counts, physical parent, and an already modified input |

The rebuilt SquashFS keeps its 64,466,944-byte partition length. It replaces
one 39,178-byte compressed slot at offset 28,669,647. The independent reader
checked all 2,084 filesystem entries, including 1,816 regular files. Only
`res/X2/__system/hsinchuReg.xdb` changed. The filesystem superblock, table
offsets, inode metadata and partition trailer matched the original.

The registry SHA-256 is
`20dde1b012976d65adbeeb6fa16315a5323d36521898e23c3d2b09930656162a`.
The offline rebuilt partition SHA-256 is
`83f8d7dbd3daec448e5db117cb38ab40ab479d2ae4d0b1d791cd6fc86ce63475`.
The toolkit includes the writer, readback validator and reproduction commands.
The working images are scratch artifacts and the archive contains the
reports and code.

## Alternate routes and coverage

The companion route inventory covers all 1,816 regular files from the normal
filesystem. It identified 367 ELF files and scanned the 366 little-endian ARM32
images for selected direct branches, relocations, symbols and strings.
Manual review distinguished real feature launches from references to an app
name used when returning to a caller. The scan found 111 targeted B/BL
branches. The additional route manifest replay verified 50 anchors across
seven source-hashed artifacts.

The XMB change addresses one startup list. Native initialization and launch
guards still need separate coverage. The additional confirmed routes include
the Browser service API for BBC, a browser middleware CLI path, a Skype CLI
resume, and the BIVL Favorites updater launch. Favorites and Gracenote search
can also dispatch through `BivlLauncher`. The service-test plugin contains a
dynamic app-name launch, with normal-menu registration unverified. Keep core Video/Settings,
shared playback and application managers, and the actual firmware updater.
The route evidence describes the guards and existing completion behavior.

The inventory cannot establish complete runtime reachability. It excludes
unresolved virtual or IPC dispatch, opaque early-boot code, and generated or
persistent state that is absent from the supplied image. A symbol or string
match alone does not establish an executable route.

## Official update, recovery and device test status

Sony documents the model's ordinary network or CD-R update and retry options.
The US CD-R instructions require a connected TV and on-screen confirmation.
Settings reset, stuck-disc removal and an ordinary retry provide different
forms of troubleshooting. The documentation does not establish firmware
restoration when startup fails, and the unit's market variant is unverified.
[Sony BDP-S580 M07.R.0631 instructions](https://www.sony.com/electronics/support/home-video-blu-ray-disc-players-recorders/bdp-s580/downloads/W0010175)

Host integrity checks passed for the original package. The local bootloader
trace confirms a kernel-header check and shows an inner XOR helper, with the
full updater rejection order and component protection still unresolved. The
stock procedure has not been exercised on this unit. No modified BIN/ID was
produced or sent to the player.

Record the actual baseline at the unit before comparing speed or behavior.
The most recent setup information says the player is powered on and has no
screen connected. On-screen navigation, movie playback, sound, and timings
require a connected display and discs. They have no measured results yet.

| Physical test | What to observe | Status |
|---|---|---|
| Cold boot | Power-on to responsive Home menu. Record Quick Start setting and firmware version if visible. | Pending |
| DVD | Insert to first playable menu. Play a chapter with sound, pause/resume and eject. | Pending |
| Blu-ray | Insert to first playable menu. Use a known BD-J title if available, then play a chapter with sound and eject. | Pending |
| Restart after disc playback | Return to Home and reopen Video/Settings. | Pending |

Timing can be compared only with the same discs, Quick Start setting, and
network conditions. There are no runtime or performance claims for the candidate.
