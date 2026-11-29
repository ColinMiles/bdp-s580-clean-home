# Hardware evidence

This table records owner reports, not automated laboratory measurements. Reports of “music and movies” are not expanded into claims that every disc format or edge case was tested.

| Build | Installation / use reported | What remains unrecorded |
|---|---|---|
| 0632 | Accepted as M07.R.0632; owner reports update prompt, all nine update steps, reboot, and automatic CD ejection; player works; System Information still 0631 | Per-format playback matrix, timings, recovery |
| 0633 | Network-menu removal reported working | Full per-format regression and timing data |
| 0634 | Successful installation; music and movies continue to play | Detailed disc identifiers/formats and controlled timings |
| 0635 | Owner reports the build was tested on the player and works great | Exact disc formats, menu/focus checks, controlled timings, and recovery |

The 0634 UI report is also evidence: Play Disc led to an Erase BD Data selection, and Video Search remained visible. This is why 0635 removes the corresponding registrations. No screenshot of 0635 on the player is available in this release.

## Test report template

```text
Player model and market variant:
Package version and ISO SHA-256:
Previous installed experiment:
Quick Start setting / network connected? / USB connected?:
CD update accepted? Steps and final outcome:
System Information version:
Cold boot -> responsive Home time (repeat count):
Empty tray: visible entries and selected control:
DVD: title/edition, selection, play, sound, stop, Home, eject:
Blu-ray: title/edition, BD-J if known, same checks:
Audio CD: same checks:
USB/local music if tested:
Settings: open submenu, return, clipping or navigation issue:
Photo of Home with disc inserted:
Unexpected behavior:
```

Do not include serial numbers, account details, or network credentials. For performance comparisons, use the same discs, settings, network condition, and timing definitions on both builds. No measured speedup is claimed yet.

