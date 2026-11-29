# Menu registration and service launch

The visible menu is assembled from registrations in `res/X2/__system/hsinchuReg.xdb`, compiled PRML descriptions, and native modules. Changing an icon or label does not necessarily remove the feature that owns it.

## Physical registry edits

The xDb writer targets the exact stock registry and `libX2.so`, both pinned by SHA-256. It models the observed `_xDb_Unlink` and `_xDb_FreeNodeChain` routines and follows the attribute-before-key removal order. Structural validation covers reachable keys, parent links, tree properties, allocator lists, and node generations. The model does not reproduce live file/journal transactions or prove persistent-overlay behavior.

The current build recipe distributes checked, same-length byte edits obtained from those reviewed outputs. Each edit includes its original bytes and expected output hash. The [historical physical rewrite note](research/PHYSICAL-VALIDATION.md) explains the original implementation and scope.

## What 0635 keeps

| Registration | Provider |
|---|---|
| plugin/01 | Settings |
| plugin/06 | Music |
| plugin/08 | Video |
| plugin/11 | Radio |
| plugin/12 | Input |

Two static categories remain: Video, presented as **Play Disc**, and Settings. Radio/Input registrations are still present; this is not a claim that every non-disc native facility has been removed. Music's Home registration is routed into Video while its file-browser identity remains Music.

The [playback routing note](playback-routing.md) explains the scoped native hook and the existing Sony Play handlers, with source hashes and saved replay results.

The retained descriptors require five readiness notifications. The count is derived from the registration list; changing a plugin initializer to return without the expected notification would be a different, potentially incomplete lifecycle change.

## What 0635 removes from Home

The new omissions relative to 0634 are plugin/09 **Buda** (Erase BD Data), plugin/51 **VideoExplorer** (Video Search), and plugin/52 **MusicExplorer** (Music Search). Their native payloads remain present. Removing Buda's menu registration does not erase BD data, remove the BD engine, or execute its delete function. It does remove that manual Home shortcut.

Earlier omissions cover the Photo/Music/Network static categories and unwanted browser, Skype, Lfx, DLNA, PARTY, and Photo registrations. The exact full list is in the [0635 menu report](../releases/0635/menu-check.json).

## Online service updater versus firmware updater

`BIVLServiceUpdater` updates service lists, icons, and associated resources. It is distinct from the firmware update mechanism. The inspected Lfx flow can check services through timers, restart refresh timers, and regenerate `lfxroot:bivl/service_list.xml`; editing a static list alone would not close those paths.

Tracing also found favorites, search, native application-manager, browser-service, and CLI routes outside a single XMB row. The delivered image removes the selected Home registrations. It does not implement every proposed native gate or prove that all optional services are unreachable.

Read the detailed [service-updater trace](research/SERVICE-UPDATER.md), [registry consumer](research/REGISTRY-CONSUMER.md), and [indirect-route audit](research/INDIRECT-ROUTES.md). Those are historical research notes; current release status is maintained separately.
