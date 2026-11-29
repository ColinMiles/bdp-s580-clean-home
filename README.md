# BDP-S580 Clean Home

> **Purpose — diagnosis, maintenance, and repair:** This project is limited to studying and maintaining an owner’s Sony BDP-S580, with the aim of keeping the unit’s existing disc and local-music functions usable and documenting its behavior. The interface work focuses on simplifying navigation around online services that no longer work. It does not aim to bypass disc protections or provide access to unauthorized media. This statement describes the project’s intent; it is not a claim that a particular modification is legally exempt or approved by Sony.

**A simpler Home menu for an older Sony Blu-ray player — with the research and tools needed to understand every change.**

This project examines Sony BDP-S580 firmware **M07.R.0631**, preserves its working disc and local-music playback, and removes obsolete online-service entries from the everyday interface. The aim is straightforward: **Play Disc and Settings**, with less clutter and clearer navigation for continued local use.

The work grew from offline firmware inspection into owner-tested CD updates. It includes a compiled PRML reader/writer, a physical xDb registry editor, a fixed-layout SquashFS 3.1 rebuild tool, and a reproducible update-image builder.

**Latest experiment: M07.R.0635.** The owner reports that 0635 was tested on the player and works great; detailed disc-format and menu-test results are not recorded. This is an independent research project, not a Sony release.

## Start here

| I want to… | Read |
|---|---|
| Understand the goal and what has actually worked | [Goals](docs/goals.md) · [Hardware results](docs/hardware-tests.md) |
| Find the latest ISO, BIN/ID identities, and test notes | [0635 release](releases/0635/README.md) · [Asset manifest](releases/0635/assets.json) · [Checksums](releases/0635/SHA256SUMS) |
| Reproduce the firmware from Sony's original files | [Build guide](docs/build.md) |
| Understand the container and integrity fields | [Firmware format](docs/firmware-format.md) |
| Trace the interface and service updater | [Menu registration](docs/menu-registration.md) · [PRML and layout](docs/prml-and-layout.md) |
| Distinguish boot-time work from later app launches | [Boot and launch](docs/boot-and-launch.md) |
| Test a CD or understand the recovery limits | [CD updates and recovery](docs/cd-update-and-recovery.md) |
| Contribute or investigate what remains | [Contributing](CONTRIBUTING.md) · [Roadmap](docs/roadmap.md) |

## What changed

The latest interface keeps two static categories. The underlying Sony movie and music providers supply the media items; Settings remains available.

```mermaid
flowchart LR
  Home --> Disc[Play Disc]
  Home --> Settings
  Disc --> Video[Sony video-disc provider]
  Disc --> Music[Sony local-music provider]
  Video --> DVD[DVD / Blu-ray playback]
  Music --> Audio[Music playback]
```

This describes routing, not a screenshot or a new tile-based renderer. Sony's category heading and playable item remain separate controls.

| Experiment | Change | Evidence |
|---|---|---|
| 0632 | Initial browser registration experiment | Owner reported acceptance, all nine update steps, and a working player |
| 0633 | Browser, Skype, Lfx/online menu omissions, including Network | Owner reported the Network-menu change worked |
| 0634 | Play Disc + Settings; local music routed into Play Disc; existing play handlers used | Owner confirmed installation and continued music/movie playback |
| 0635 | Remove Erase BD Data, Video Search, and Music Search from Home; improve heading size, spacing, and selection contrast | Owner reports successful on-player test and that it works great; detailed test matrix not recorded |

The package version advances, while the compiled System Information label remains **M07.R.0631**. The version label alone does not identify which custom package was installed.

## Method

1. Identify the exact original BIN/ID pair by SHA-256.
2. Decode the update envelope and inspect the filesystem, registry, resources, and native code.
3. Prefer removing feature registrations over deleting payload files or disrupting shared managers.
4. Apply changes only when source bytes and output hashes match the reviewed profile.
5. Rebuild inside the original compressed slots, preserving file lengths, metadata, partition boundaries, and update-disc layout.
6. Recalculate known integrity fields; independently read back every filesystem entry and the finished disc image.
7. Report physical installation/playback results separately from offline validation.

For 0635, only **two logical files differ from the working 0634 build**: `hsinchuReg.xdb` and `xMBarDesignData.prml`. The native playback and Settings binaries are unchanged. The full experiment changes seven files relative to stock 0631.

## Source and release layout

```text
build.py                     Rebuild 0635 from the original Sony BIN/ID
tools/                       PRML, SquashFS, xDb, envelope, evidence tools
profiles/bdp-s580-m07-r0631/   Checked byte edits and payload-free CD metadata
docs/                        Current explanation and practical guides
docs/research/               Detailed historical analysis, explicitly dated by stage
tests/                       Firmware-free regression and rejection tests
releases/0635/               Release notes, checksums, validation receipts
dist/0635/                   Local ISO/BIN/ID bundle; ignored by Git
```

Large generated payloads are intended as **GitHub release assets**, not objects in Git history. A source checkout requires the original Sony firmware to rebuild. The prepared local `dist/0635` folder contains the most recent ISO and its extracted BIN/ID pair; an [asset manifest](releases/0635/assets.json) records their identities. Publication status is explicit in that manifest.

To rebuild, you need the original Sony `MSB07-FW.BIN` and `.ID`, Python 3.11+, an ISO-capable libarchive `tar`, and an installed libdeflate library. The builder outputs the ISO, BIN/ID pair, SHA256SUMS, and a validation report. [Build instructions and exact command](docs/build.md).

## Boundaries

The supported research profile is this exact S580/M07 input pair. Related models are not validated by these results. Removing a Home entry does not prove every alternate native/IPC launch path is disabled. No startup-speed improvement has been measured. The external initrd, complete early mount sequence, and failed-flash recovery remain unresolved. A firmware update can leave a player unusable; ordinary settings reset is not a verified firmware restore.

## Prior work

**Acknowledgment:** This project is inspired by and gives credit to Malcolm Stagg's [Project BDP](https://malcolmstagg.com/bdp-s390.html), an important earlier resource on Sony Blu-ray firmware research. Stagg's [BDP-S390 firmware-format write-up](https://malcolmstagg.com/bdp/s390-firmware.html) informed the background for this work, and the clear, topic-by-topic presentation of Project BDP inspired this project's documentation structure. The S580 tools, observations, and test results here are specific to this investigation; they do not imply compatibility with other models or reproduce Stagg's software.

See [third-party attribution](THIRD_PARTY.md) and [licensing status](LICENSING.md). Sony's firmware and bundled components retain their own ownership and terms.

