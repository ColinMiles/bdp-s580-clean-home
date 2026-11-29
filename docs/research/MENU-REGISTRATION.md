> Historical research note. Status and commands describe the original investigation stage; see [current project status](../../README.md) and [current build instructions](../build.md). Local scratch references may not be included.

# Sony BDP-S580: menu/plugin registration trace

Offline analysis of M07.R.0631, 2026-11-18. Objective: identify registration and launch controls for a disc-focused player before deleting application payloads.

The later physical validation report records the standalone xDb and SquashFS rewrite, plus additional indirect routes and remaining device checks. [Physical validation report](<original-workspace>/outputs/sony-bdp-s580-physical-validation.md)

## Main finding

The best-supported first suppression targets are explicit registrations in `hsinchuReg.xdb`:

| Logical registry key | Feature | Initial treatment |
|---|---|---|
| `/system/xMB/plugin/50` | Web browser | Omit from future plugin registration |
| `/system/xMB/plugin/53` | Skype | Omit from future plugin registration |
| `/system/xMB/plugin/10` | Lfx online services | Omit from future plugin registration |
| `/system/xMB/category/10` | Lfx online category | Omit together with online plugin registration |

This is a logical configuration proposal, not a binary patch. It preserves the application executables, libraries, native modules and resources. No firmware bytes or player settings were changed. The follow-up resolved the actual list consumer and readiness contract: correctly omitting the three plugin rows removes both their queued loads and their contributions to the expected ready count (16 to 13). Native player initialization and launch paths are separate and also need feature guards.

Keep `/plugin/08` Video, `/plugin/01` Settings, `/plugin/51` VideoExplorer, `/plugin/09` Buda, and their core categories. Keep Music/MusicExplorer during initial validation; shared navigation and disc behavior have not been shown independent of them. DLNA, PARTY, Photo and Radio are later candidates, not part of this first four-record proposal.

## Reconstructed layers

1. `libX2`'s `Framework_LoadFunction` at `0x00140bec` obtains the framework interface and passes `boot:main.prml` through it. The string is supplied at `0x00140c8c`, with the indirect interface call at `0x00140c94`.
2. `main.prml` declares the app-state manager, ServiceActivator, a boot font, and the Busy app. It does not list online service tiles.
3. The unnamed libX2 consumer at `0x22d728..0x22db98` uses the explicit system root (-2), with `/xMB/category` and `/xMB/plugin` paths. These correspond to the decoded `/system/xMB/...` records. A plugin value contains a resource URI such as `pack:xMB_Plugin_WebBrowser/xml/xMB_Plugin_WebBrowser.xml;;wait=1`.
4. The consumer builds resource lists, sums the numeric `wait` values and synchronously broadcasts expected-count message `0x64`. Subsequent mainloop processing queues each resource through `xApp_Queue` and polls `xApp_GetAppByFilename`. The associated PRML declares its native interface. These are application-load queues, not direct external-process execution.
5. Feature initializers broadcast ready message `0x66`. `XLauncherAppBase` records ready arrivals and completes at exact equality with the expected count. The Lfx module independently manages online-category population, service refresh and launch dispatch.
6. The native player's `application_notify(2)` separately initializes, registers and synchronously starts native browser variants, Vudu and Skype agents. This path does not read the XMB registration list. AMB start creates app infrastructure and invokes initialization; AMB resume invokes a different callback that can launch external payloads.
7. Launches into `BIVLServiceUpdater` route backend requests that can update and rewrite a service-list file. Editing only the static XML placeholders does not suppress these other paths.

These are static relationships. The actual cold-boot invocation order and timing on the physical unit remain unobserved, and the opaque early initrd still limits the broader startup reconstruction.

## Compiled PRML: format now validated

All 389 PRML files, totaling 7,195 records, parse successfully. Every child/sibling tree consumes the exact record sequence, and independent serialization reproduces every original byte. The calculated expanded DOM allocation size matches the header for all files.

Relevant libX2 functions:

| Function | Link-time address | Observed behavior |
|---|---|---|
| `xRODOMdecompressDocument` | `0x0032367c` | Checks `prml` magic and uses source DWORD +4 as expanded DOM allocation size |
| `_xRODOMdecompressElement` | `0x00322fbc` | Record header shifted right four gives expanded element size; source flags select attributes, child and sibling |
| `_xRODOMdecompressAttr` | `0x00322ddc` | Reads attribute count and packed NUL key/value strings |

Flags at the source record's second DWORD: bit 0 attributes, bit 1 child, bit 2 next sibling. This interpretation is confirmed by ARM instructions as well as all-file validation.

`xMBar.prml` declares `xMBar/xMBar`; the browser, Skype, Lfx and BIVLServiceUpdater PRML files separately declare their matching native interfaces. Replacing a native name with an invalid one would create a load failure rather than a clean disabled feature. Changing PRML structure also requires recalculating its allocation-size header.

## Registry: exact configuration recovered

The 98,304-byte xDb registry decodes to 669 key nodes. Node generations, bounds, parent IDs, tree links and extension string chains validate. Long strings are reconstructed across extension blocks; ordinary strings scans miss parts of the values.

All 16 plugin registrations carry `;;wait=1`. The consumer parses the value with decimal `strtol` at `0x22dadc` and adds it to r7 at `0x22dae0`. It passes that sum as message `0x64` at `0x22db7c`, before plugin queueing. This is a numeric expected count, not a request to hide a feature or disable loading.

The initial proposal removes four logical key records from a copy of the decoded tree (669 to 665). It does not rewrite the physical xDb nodes or unlink their binary tree/value chains. Raw file offsets and generation-bearing node IDs are not safe replacement targets by themselves.

`StaticRelsRegionMap.txt` lists built-in interface ranges including xMBar, app-state manager, SystemManager, Settings and shared menu infrastructure. Browser, Skype and Lfx are absent from that built-in map and have separate native module files. Shared infrastructure should remain intact.

## Shared registration/loading mechanisms

`libX2` exposes separate functions for each layer:

- `xAppStateManager_RegisterAppEntry` at `0x001cc684`: registers app entries under locking and routes through the controller/system-manager interfaces.
- `XDllUtil::LoadDll(...)` at `0x0019bfe0`: finds an existing DLL data record or creates one, queues its descriptor, and records interface consumers. Requesting an interface is separate from a user launching the application.
- `npCoreDll_LoadB_0` at `0x001b7988` and `npCoreDll_Load_0` at `0x001b7a08`: load descriptor arrays, store handles, and return failure if a load returns no handle. Arbitrary broken resource/native names can therefore propagate errors.
- `xMB_Plugin_Media_AddPluginWithxMBIF` / internal helper at `0x0025e43c`: resolves category/plugin information and reaches the plugin manager.
- `PM_MBPluginManager::RegisterPlugin` at `0x0025eb9c`: allocates and initializes a plugin object, adds it under a mutex, and registers callbacks.
- `XmbPluginBase::AddPlugin` at `0x002fbb10`: records the plugin and its associated state for later cleanup.

These generic routines are shared with local media. They are useful tracing points, but a global no-op patch to any of them would affect disc/menu functionality.

Browser and Skype native constructors request shared interfaces through `XRelBase::LoadDll`. Browser `OnInitPlugin` additionally registers a menu message. Disabling their parent registration avoids making those modules initialize merely to remove their visible entries later, subject to validating the parent consumer and readiness handling.

## Resolved registration consumer and readiness lifecycle

The registry interface is loaded at `0x22dc88..0x22dca0` and stored in xMB globals +0x18. Its table at `0x460484` resolves +0x34 to `xRegistry_GetString`, +0x4c to IteratorCreate, +0x50 to IteratorNext and +0x54 to IteratorDestroy. These indirect calls explain why the earlier direct-call scan missed the consumer.

The consumer's PIC base is `0x4575f8`. Literal additions at `0x22dba4`, `0x22dbb0` and `0x22dbb4` resolve to `/xMB/category`, `/xMB/plugin` and `wait`. Root argument -2 is the fixed system root; -3, rather than -2, selects the mutable default root. The default database declaration resolves to `boot:hsinchuReg.xdb`. Initialization permits model-specific filename substitution; only the baseline xDb was found in this normal filesystem. The reviewed iterator/value wrappers use one active database, with no second-database fallback at that layer; later replacement or mutation remains unobserved.

Plugin resource strings are appended/deduplicated through helper `0x22cf00`; this helper is not a module loader. Mainloop callback `0x22e894` calls the consumer at `0x22e8d4`, and only after its count broadcast returns does it process the startup lists. A new plugin node is marked queued at `0x22fbcc`; call `0x22fbdc` uses app-interface +0x40, resolved by relocations to `xApp_Queue`. Later `0x22fb44` polls app-interface +0x10, `xApp_GetAppByFilename`. The interface is xApp, not DOM.

The separate completion path is now established:

| Stage | Address | Effect |
|---|---|---|
| Publish expected count | `0x22db7c` | `xMB_BroadcastMessage(0x64, sum(wait))` |
| Receive expected count | `0x2f8bec..0x2f8bf8` | Calls `SetNumPluginToWaitReady` |
| Store expectation | `0x2fa784` | Writes object +0x17c; zero calls completion immediately |
| Feature ready notification | `0x2fb458..0x2fb464` | Broadcasts message 0x66 through xMB interface |
| Receive ready notification | `0x2f8754`, `0x2f8ae8` | Calls `AddReadyPlugin` |
| Record arrival | `0x2fa8cc` | Increments/stores observed count at object +0x170 |
| Finish | `0x2fa8e4..0x2fa900` | Exact observed/expected equality calls virtual slot +0xbc |
| All-ready effect | `0x2fa79c` | Sets xMB flag 0x40 and sends app-state message 0x33 |

The primary xMBar vtable's +0xbc target forwards to the base completion method at `0x29c148`. The ready-arrival function ignores subsequent arrivals once flag 0x40 is set. The inspected AddReadyPlugin path appends IDs without a preceding duplicate-ID search; an extra ready notification can therefore satisfy a count prematurely. The setter checks zero immediately but does not independently reconcile already-arrived nonzero counts. Publishing the count before queueing matters.

Browser and Skype initializers tail-call `BroadcastPluginReady` at module VAs `0x2414` and `0x2798`; Lfx calls it at `0x5e4c`. A tool scanning only BL calls would miss the first two tail branches. Deleting the resource or returning before this notification while retaining its `wait=1` row leaves an unmet expectation. Conversely, changing `wait=1` to `wait=0` still queues the resource and can allow premature completion. Correct row omission keeps this consumer's queue and count aligned.

## Native player routes that bypass menu registration

`application_notify` at `bdpprog:0x7adc6c`, on event 2, contains separate native init/register/synchronous-start sequences. Browser variants include the ordinary browser, BBC browser and RUI browser. Vudu and Skype have their own sequences. The same function also initializes core playback and BD+ components, so suppressing the whole function is inappropriate.

AMB lifecycle commands are distinct: command 1 reaches `c_app_start` via `0x7b09e4`, while command 2 reaches `c_app_resume` via `0x7b27a8`. Start installs callbacks from registration structure +0x1c and invokes its initialization callback through internal message 0. Resume uses internal message 3 and callback offset +0xc (registration structure +0x28). Native start can create widgets, timers, IPC and app threads; it is not proof that the external client executable is launched at that point.

The existing resume/process paths include Vudu's `init_vudu_stub` fork/exec of `/usr/local/bin/vudu.sh`, Skype's conditional `ipcd_exec` path and browser initialization paths reachable through browser, RUI and BBC integration. These bypass the parent XMB registration controls.

Playback requests also have existing result-completion wrappers. `CPlayback::pbk_vudu_start`, `pbk_skype_start` and `pbk_browser_start` store the native return code through the caller's `Pi` output at `0x8d5884`, `0x8d5a08` and `0x8d5d84`. The native methods already have failure returns. A future feature gate should use an existing native failure path with the wrapper intact, rather than replace the wrapper with a bare return and omit its result. A unique "feature disabled" result code has not been established.

The native methods ignore `a_amb_resume_app`'s result and then return zero (Vudu `0x727b28`, Skype `0x7b699c`, browser `0x723d00`). Native registration omission alone can therefore produce false successful-start results. Pair per-feature registration suppression with native entry guards before function-switch/state changes, preserving the outer result wrappers.

The companion follow-up report records the exact native block addresses and process launches. This establishes concrete bypasses, not an exhaustive proof that no additional indirect route exists.

## Service updater: four launch routes and persistent regeneration

The Lfx module's `OnInitPlugin` at `0x577c` registers 13 messages, constructs Playback, Info, Event, GraceNote, Config and BivlBridgin stubs, calls `vGetServiceInfo`, and broadcasts plugin readiness. The readiness call at `0x5e4c` was independently checked against ELF relocation-resolved imports.

`vGetServiceInfo` at `0x506c` conditionally loads Sols/SolsNeo resources and calls `AddPlugin("Sols",100)` and `AddPlugin("Sols",1)` at `0x510c` and `0x5120`. Returned handles are retained in the object. These category additions are narrower targets than the shared menu manager, but suppressing only them leaves online integration active.

`nGetAppEntryId` at `0x470c` maps:

| Selected service URI | App name |
|---|---|
| `X2://UPDATER` | `BIVLServiceUpdater` |
| `X2://IVG1` | `LfxVideoGuide` |
| `X2://IVG2` | `YouTube` |
| `X2://IVG3` | `LfxMessages` |
| `X2://BROWSER` and `X2://NATIVE_APP` | `BivlLauncher` |

Unknown URI values fall back to `LfxVideoGuide`; replacing a URI with arbitrary text is not a reliable disable switch.

`vLaunchServiceUpdater` at `0x2dc0` is reached from Easy Setup (`0x3238`), menu callback (`0x3494`), selected-service dispatch (`0x4c40`) and message dispatch (`0x543c`). Hiding a single updater tile covers only one route.

The generic default service XML contains four placeholder updater entries, and the US version contains five. Their service IDs/names are empty; they do not enumerate the running player's Fandango/Vudu cache.

Refresh scheduling is separate: `OnReceiveTimerCallback` calls `vCheckServiceUpdate`, issuing backend command `0xb`. A successful callback path schedules another refresh through `vRestartRefreshTimer` / `AddTimerByTime`. The updater UI issues command `0xc`.

Backend `UpdateServiceHandler` dispatches those commands to separate check and update workers. The update worker can fetch resources/certificates/icons and reaches `Update_LocalServiceList` at `xLfxNetService.rel:0x1ec94`, writing `lfxroot:bivl/service_list.xml`. The virtual filesystem's actual mount mapping is not established here, but the write path shows that static defaults are not the sole source of displayed service entries.

`BIVLServiceUpdater` updates online service data. Firmware updating is a different function and should be preserved.

## Proposed implementation boundaries

1. Suppress the browser, Skype and Lfx parent plugin registration records and the matching Lfx category as one initial experiment. Preserve payload files and shared libraries.
2. Preserve the resolved count/load relationship: actual row omission excludes both queueing and the wait contribution. The proposed three plugin omissions reduce the expected count from 16 to 13. Do not substitute wait=0 or drop ready notifications while leaving rows present.
3. Independently guard the paired per-feature native initialization/registration/start sequences and native resume/Playback entry points, including browser/BBC/RUI variants. Preserve shared AMB/app managers and the Playback result wrappers. Also cover Easy Setup, message dispatch and direct updater launches.
4. If any Lfx integration must stay, separately suppress refresh scheduling/restarts and updater dispatch with valid offline completion behavior. Letting requests fail after entering a waiting state can create new delays.
5. Test cold boot, Video/Settings navigation, DVD, Blu-ray including BD-J menus, audio/video output, eject and restart. Measure startup before claiming a speed benefit. Payload deletion comes only after reachability and dependency checks pass.

The supplied logical proposal is reviewable configuration intent. It is not a flashable image, a tested disable patch, or evidence that the resulting menu has been observed on the player. The registration consumer and wait/count protocol are now resolved statically. Physical xDb writing, possible later registry population, exhaustive indirect reachability, service caches, component integrity, recovery and runtime disc behavior remain open.

## Updated tools and evidence checks

`menu_plan.py` reads the actual binary xDb, validates node generations/links and checks the logical omission plan. It derives the 16-to-13 count change and rejects protected core omissions, stale locators, conflicting retention and ambiguous wait weights. It does not write xDb or delete payloads.

`elf_contract.py` replays reviewed source-hashed ARM/ELF evidence: PIC strings, interface relocations, direct/tail branch targets and instruction bytes. It is an evidence checker, not a decompiler or proof of runtime reachability. `validate_menu.py` exercises the plan and evidence tools, including negative cases. Commands and recorded results are in the updated toolkit README and validation directory.

Question status: exact registry consumer **resolved statically**; wait/readiness completion **resolved statically**; named native bypass and result paths **traced, with indirect reachability limits**; safe physical edit/update acceptance and actual DVD/Blu-ray validation **unresolved**.

## Evidence

Main library SHA-256: `9aefe5f671c036fc59f6a64f523b3d7e61eaf0f5ca6add912e2a39d463d9c99c`.

REA independently inventoried 14,603 libX2 exports as ARM ELF32, with no inventory issues. Complete parent evidence ID: `ev_2bd12b57c3548c5f7e214a79c001eed2efa954df3e46c453f8b1c56ae027c4b6`; summary ID: `ev_6568b14e02a35adfbc10c9d6bf44e4e549859bcde5b62ab65e0ce82d13c7b1aa`. This establishes exported-symbol metadata, not runtime reachability.

The evidence archive contains decoded PRML/registry records, source hashes, focused ARM disassemblies, import/relocation cross-checks and local parser/trace scripts. Linear PIC constant propagation was used only to locate candidate references; findings above rely on resource validation or reviewed instruction sequences. No firmware executable was run.
