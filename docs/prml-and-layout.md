# PRML and the Home layout

Sony's compiled PRML resources describe categories and shared layout values. The reader/writer preserves ordered roots, children, and attribute pairs, including duplicate attribute names. It validates string encoding, flags, four-byte alignment, tree structure, and the expanded allocation header.

The supported format follows the reviewed `libX2` decompression routines and the local resource corpus. It is not a general XML implementation. Unknown variants fail rather than being guessed.

## Keeping resources in place

A decoded document can be edited structurally, but the filesystem rebuild requires the encoded file to keep its original length. The category edits use numerically equivalent decimal coordinate spellings when extra bytes are needed. The layout edit uses same-width numeric values. Arbitrary bytes appended after a PRML document are rejected.

```sh
python tools/tool.py prml-read input.prml editable.json
python tools/tool.py prml-write editable.json rewritten.prml
```

## 0634 to 0635

0634 established the Play Disc and Settings headings, a disc icon, local-music routing, and existing Sony play actions. The owner found that Erase BD Data was highlighted below Play Disc and that Video Search still appeared.

0635 removes those competing Home registrations plus Music Search. Its selected category has 96-by-96 icon bounds, compared with 56-by-56 for the neighboring category. The primary heading increases from 24 to 28 in the 960-by-540 design coordinate system, spacing increases from 220 to 240, and the headings move upward with additional separation above the media row. Settings list behavior and the native playback code remain unchanged.

The [layout report](../releases/0635/layout-check.json) records the complete numeric delta. These settings remain subject to the renderer's scaling and animation; they are not a measured screenshot of the physical player.

## Focus is still a hardware question

Play Disc retains category order 0 and Settings order 1. The category heading and its playable item remain separate controls. Removing the erase/search rows eliminates the specific unwanted choices; no universal forced-disc-focus hook is added. Saved selection, media recognition, USB contents, cold boot, and returning from playback still need testing.

There is no new synthetic Play item when the tray is empty. A full tile renderer and an explicit empty-tray interaction are future UI work. The earlier conceptual mockup is not evidence of the shipped screen.
