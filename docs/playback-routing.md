# Preserving local music and disc playback

The simplified Home uses the existing Sony providers and play handlers. This is a narrow routing change introduced in 0634, followed by the owner's report that music and movies still play. 0635 retains those native binaries unchanged.

## Music appears under Play Disc, but remains Music internally

In the stock `libX2.so`, the reviewed `xMBFB_MBPlugin::Initialize` path copies the provider name for Home registration and separately initializes the file-browser manager. The 0634 patch hooks the display-name copy at VA `0x25a588`.

The helper compares the complete NUL-terminated name byte by byte. Only exact `Music` is presented to that Home copy as `Video`; `MusicExplorer`, `Music_DLNA`, lowercase `music`, short prefixes, and other names remain unchanged. The original source register stays intact for file-browser initialization. This avoids changing the Music utility's media classification or file-browser identity.

The helper occupies 64 bytes in the reviewed duplicate constructor body beginning at `0x25a78c`. The duplicate constructor entry at `0x25a788` branches to its equivalent constructor at `0x25a6e8`. The original preparation checked equivalent constructor semantics, direct branches into the borrowed range, symbol starts, and relocations. This is specific to the pinned library; it is not a general code-cave recipe for arbitrary firmware.

The [saved routing replay](../profiles/bdp-s580-m07-r0631/routing-check-0634.json) exercised exact names, prefixes, different case, and unaligned input strings at a nonzero load base. It is a bounded instruction replay, not an emulation of the full player.

## OK uses the existing Play handlers

| Module | Reviewed key-6 row | Change |
|---|---:|---|
| Music | VA 0x16350 | Function field +0xa4: BrowseHandler 0x4e4c → MusicPlayHandler 0x5070; mode +0x9c: 0 → 2 |
| Video | VA 0x1629c | Function field +0xa4: BrowseHandler 0x52c4 → VideoPlayHandler 0x5884; existing mode 4 retained |

The resulting handler/mode pairs match each provider's existing Play action at key 0xa8. Relocation-backed function fields and named handlers were checked during preparation. No new decoder or disc engine is introduced.

The [native byte-change receipt](../profiles/bdp-s580-m07-r0631/native-edits-0634.json) records the source and output hashes and exact changed bytes. The current [0635 patch profile](../profiles/bdp-s580-m07-r0631/patches-0635.json) includes these same native results alongside the registry and PRML changes.

## Focus is separate

Routing Music into Video does not by itself rewrite every category/focus utility. The current experiment removes the unwanted Home rows and preserves Sony's existing recognition/focus behavior. The remaining focus cases are listed in the [UI notes](prml-and-layout.md) and [hardware checklist](hardware-tests.md).
