# CD update acceptance and recovery

The owner has reported successful custom CD updates, including all nine steps for 0632 and continued operation after subsequent experiments. That establishes acceptance of those particular packages on that unit. It does not establish acceptance on every related player or recovery from a failed flash.

## Preparing a test disc

Use the ISO from the intended release, verify its SHA-256, and burn it **as an image**, not as a file placed onto another data disc. The root must contain `MSB07-FW.BIN` and `MSB07-FW.ID`. The [0635 checksum manifest](../releases/0635/SHA256SUMS) includes the individual members so the burned files can also be checked.

Sony's model-specific instructions call for a compatible TV, Quick Start Mode off, a new finalized CD-R, on-screen confirmation, and uninterrupted power throughout the update. Follow the instructions applicable to the player's market variant. Sony's documentation describes its official firmware, not a guarantee for modified images. [Sony M07.R.0631 instructions](https://www.sony.com/electronics/support/home-video-blu-ray-disc-players-recorders/bdp-s580/downloads/W0010175).

The experiment offers package version **M07.R.0635**. The compiled System Information string is expected to remain **M07.R.0631**. Keep a record of the ISO hash and update result; do not use that displayed string alone to distinguish custom builds.

## Recovery status

Ordinary update retry, settings reset, and stuck-disc troubleshooting are different operations. None has been demonstrated here as restoration after a modified image prevents startup. Duplicate partition references are not proof of rollback. No verified force-flash, downgrade, or unbrick procedure is provided.

Keep the original download and prior working artifacts for research, but do not treat their presence as proof that the player will accept a reinstall. Never interrupt an active update based on a generic reset instruction.

## Test after installation

Check Home, enter and leave Settings, and test DVD, Blu-ray, and audio CD separately. For each, record insertion, selected item, OK-to-play behavior, sound/picture, stop, return to Home, and eject. Also test cold boot with a disc loaded, the empty tray, and USB-present selection if used. Report exactly which media were tested using the [hardware template](hardware-tests.md).

The [historical recovery analysis](research/UPDATE-RECOVERY.md) contains the earlier static observations. Its pre-installation status is superseded by the current hardware table, while its failed-flash recovery limitations remain open.
