> Historical research note. Status and commands describe the original investigation stage; see [current project status](../../README.md) and [current build instructions](../build.md). Local scratch references may not be included.

# Clean Home 0635: follow-up to the owner-tested 0634 build

On 2026-11-28 the owner reported successful installation of 0634 and continued music/movie playback. They also reported that Play Disc selected Erase BD Data and still displayed Video Search. The next trial removes those Home-menu registrations and Music Search. Playback for 0635 has not yet been tested.

The initial linter deliberately retained Buda and VideoExplorer during early validation (see MENU-REGISTRATION.md). That remains the default policy. The explicit `clean-home-0635` profile now requires the Settings, Music, and Video providers plus the Video and Settings categories, and validates their resource owners. It allows removal of the extra Home shortcuts. This is an experimental scope change, not proof that every indirect runtime dependency is absent.

## Shipped-artifact evidence

- `xMB_Plugin_Buda.rel` supplies the `IDMR_TEXT_XMBDIALOG_BDERASE_STRING` label and `XmbBdData.png` artwork. Its defined functions include `BDDelete`, `BDOptionMenu`, `HandleItem`, and `GetItem`. `OnInitPlugin` at 0x2c58 only branches to `BroadcastPluginReady`. It is the manual erase interface, distinct from the preserved BD engine. The registry removal never executes BDDelete or erases storage.
- `xMB_Plugin_VideoExplorer.rel` contains `IDMR_TEXT_XMB_UTILITY_VIDEO_SEARCH_STRING` and `XmbVideoSearch.png`. Its `OnInitPlugin` at 0x2420 checks the disc-information/network-browse feature, optionally registers message 4, and announces readiness.
- `xMB_Plugin_MusicExplorer.rel` supplies the matching Music Search label/artwork. `OnInitPlugin` at 0x2418 follows the same pattern. This is distinct from the retained Music provider.
- The physical xDb edit removes plugin leaves 09, 51, and 52 in addition to the 0634 omissions. Remaining expected readiness decreases from 8 to 5; no hardcoded count is introduced. The observed consumer derives the count from retained `wait=1` descriptors.
- libX2, Music, Video, Settings, and the player executable remain byte-identical to the 0634 release. The three omitted plugin payloads are retained byte-for-byte. This change prevents their normal Home registration; it is not a claim that all possible alternate launch paths have been removed.

## Focus and layout limits

Play Disc keeps category order 0, Settings order 1. Removing the erase/search rows eliminates the specific unwanted Home choices. The existing focus logic still handles saved selection, media discovery, and USB items. It does not become a universal forced-disc selection hook. No native focus override is added in this trial. Cold boot, stop/return to Home, audio CD, empty tray, and USB-present focus need hardware verification.

The PRML layout gives the selected category 96-by-96 icon bounds versus 56-by-56 for its neighbor, larger title type, and wider category spacing. The item list and Settings navigation are retained. Sony's existing artwork and menu renderer remain; a new tile renderer and an empty-tray Play action are not implemented.

Reproduction: run `work/0635-build/registry.py`, `layout.py`, then `package.py work/0635-build/final-plan.json`. The builder refuses to replace an existing release directory. `audit.py` validates the final release against the owner-tested 0634 ISO, including all filesystem entries and the exact two-file logical delta.
