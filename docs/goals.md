# Goals

The player still does the useful part of its job: playing discs and local music. Its aging online-service interface adds choices that the owner no longer wants. This project makes the useful functions easier to find while documenting how the firmware actually works.

## Product goals

- Make Play Disc and Settings the two clear Home destinations.
- Preserve Blu-ray, DVD, and local music paths, including the existing Sony playback handlers.
- Remove obsolete service shortcuts and unnecessary bridge/streaming entries from Home.
- Improve readability and selection feedback within the shipped renderer.
- Make future experiments reproducible and small enough to review against a known working baseline.

## Engineering goals

Use exact source identities, explicit byte preconditions, fixed-length resource edits, physical registry validation, and independent image readers. Keep the update mechanism, partition layout, and shared playback infrastructure intact. Prefer registration changes before payload deletion.

## What success means

A user can identify the disc action, start a movie or music, return to Home, and reach Settings without being sent toward dead online services or an erase shortcut. The build should explain exactly what changed and prove that unrelated file contents and metadata did not change.

## Research goals still open

Measure cold boot and disc-to-play timing under controlled conditions. Resolve the external initrd transformation and actual mount/launch sequence. Cover optional native initialization and indirect launch routes before claiming a smaller runtime workload. Establish a recovery method on hardware before claiming one exists.

Warning-skipping, DRM changes, region changes, and wholesale replacement of Sony's playback engine are not implemented features. The current work also does not provide a new operating system or a complete tile UI.
