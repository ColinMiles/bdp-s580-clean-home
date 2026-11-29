> Historical static analysis; not a player boot trace. See [current status](../../README.md).

# Service updater and Lfx plugin tracing

Scope: offline ARM instruction, ELF symbol/relocation, vtable and resource-literal analysis of this M07.R.0631 package. No firmware code or device commands were executed. Addresses for `.rel` modules are link-time virtual addresses, not measured runtime addresses. Files were not patched.

## Registration and integration are separate from application launch

`xMB_Plugin_Lfx.rel` is the online-service menu plugin. `XmbPluginLfx::OnInitPlugin()` begins at `0x577c` (2,152 bytes). It registers 13 XApp messages via `XAppBase::RegisterMessage`, constructs Playback, Info, Event, GraceNote, Config and BivlBridgin client stubs, calls `vGetServiceInfo()` at instruction `0x5e44`, then calls `BroadcastPluginReady()` at `0x5e4c`.

The direct call to BroadcastPluginReady is a lifecycle requirement to investigate before suppressing the whole initializer: a caller may wait for readiness. A blanket early-return patch has not been validated.

`vGetServiceInfo()` at `0x506c` reads the current service state and, under product/region conditions (`bSolsExist()` plus `SetDestIsExpressionSEN()`), loads either `pack:xMB_Plugin_Lfx/xml/xMB_Category_SolsNeo.xml` or `pack:xMB_Plugin_Lfx/xml/xMB_Category_Sols.xml`. It calls `XmbPluginBase::AddPlugin("Sols",100)` at `0x510c` and `AddPlugin("Sols",1)` at `0x5120`, saving returned handles at object offsets `+0x194` and `+0x198`. This is a specific online-category addition point; suppressing it alone does not disable Lfx message registration, stubs or service refresh.

The category-name string is at module VA `0xa54c`; SolsNeo and Sols resource strings are at `0xa4e8` and `0xa51c`. These were resolved from the ARM PIC base `0x143a0` and literal offsets, not inferred only from file names.

## URI-to-application dispatch

`XmbPluginLfx::nGetAppEntryId(const char*)` at `0x470c` compares the selected service's ui_bundle URI using `strcasecmp` and chooses an application name before calling generic app-manager interface slot `+0x58`:

| URI | Resolved app name | Evidence |
|---|---|---|
| `X2://UPDATER` | `BIVLServiceUpdater` | compare `0x4758`, branch `0x47f0`, assignment `0x47fc` |
| `X2://IVG1` | `LfxVideoGuide` | compare `0x4770`, branch `0x4848` |
| `X2://IVG2` | `YouTube` | compare `0x4788`, assignment `0x4864` |
| `X2://IVG3` | `LfxMessages` | compare `0x47a0`, assignment `0x4878` |
| `X2://BROWSER` | `BivlLauncher` | compare `0x47b8`, assignment `0x47e8` |
| `X2://NATIVE_APP` | `BivlLauncher` | compare `0x47d0`, same assignment |

An unknown URI falls through with the initial app-name value `LfxVideoGuide`; disabling a URI by changing it to an arbitrary unrecognized string would therefore not necessarily suppress dispatch.

`vLaunchBivlApp()` at `0x4b38` obtains selected appinfo data, calls `nGetAppEntryId()` at `0x4b94`, and compares the selected ui_bundle specifically against `X2://UPDATER` at `0x4c1c`. Subject to EULA/product and service-status branches, it calls `vLaunchServiceUpdater()` at `0x4c40`. Other selections use the general app interface launch path.

`vLaunchServiceUpdater()` at `0x2dc0` resolves both `BIVLServiceUpdater` (string VA `0xa194`) and `xMBar` (`0xa1a8`) through generic app-manager slot `+0x58`, packages a `0x38c`-byte parameter block and invokes launch slot `+4` at `0x2e38`. These indirect slots require the parent generic-manager trace to bind the exact interface type.

Direct callers to vLaunchServiceUpdater include:

- `vLaunchFromEasySetup()` at instruction `0x3238`.
- `MenuCallback()` at `0x3494`.
- `vLaunchBivlApp()` at `0x4c40`.
- `OnReceiveMessage()` at `0x543c`.

Thus removing only the `X2://UPDATER` entry from a default service-list XML is insufficient to block every updater-launch path.

## Automatic service checks and timers

`vCheckServiceUpdate()` at `0x2b40` changes a plugin/backend state through interface slot `+0xa4`, then, when its network-service pointer exists, sends command `0xb` through the callback form of the Lfx request interface at `0x2ba0`.

`OnReceiveTimerCallback()` at `0x2bb8` updates a state through the same backend slot and tail-calls `vCheckServiceUpdate()` at `0x2be0`.

`CheckServiceUpdateCbk()` at `0x8318` distinguishes status values 8, 9 and 10. The status-8 branch gets `nGetRefreshTime()` and calls `vRestartRefreshTimer()` at `0x83e8`; the restart function at `0x3928` stops the previous timer and calls `XAppBase::AddTimerByTime` at `0x3950`, multiplying the supplied period by 1,000. This is a timer-driven online-service-check path. The enum meanings and whether the first check fires during power-on were not fully reconstructed.

Suppressing service menu entries therefore needs separate consideration from suppressing refresh scheduling. Removing only visible icons leaves this integration path intact.

## Updater UI to backend work

`BIVLServiceUpdater.rel` implements the service updater application, not the firmware updater.

- `BIVLServiceUpdaterApp::OnInitGui()` at `0x6718` copies startup parameters, registers several UI windows and switches the main updater window.
- `BIVLServiceUpdaterWnd::OnOpen()` at `0x9ed4` branches on parameter/state values. In the state-1/3 branch it calls `StartUpdate()` at `0x9f60`.
- `StartUpdate()` at `0x8fd8` invokes Lfx service vtable slot `+0x1c` with request command `0xc`, caller name `BIVLServiceUpdater`, and a zeroed 12-byte parameter block. The username string is a routing identifier, not user credentials.
- Vtable `_ZTV13LfxNetService` at `0x7a068` (in `xLfxNetService.rel`) confirms object vptr base `0x7a070`: slot `+0x1c` is `SendRequest(const char*,command,void*)` at `0x6298`, slot `+0x20` is callback-overload `SendRequest(command,void*,callback,const char*)` at `0x673c`.
- The callback overload routes commands `0xb` and `0xc` through `UpdateServiceForm::SendRequest` at `0x6834` (mask `0x1800` selects them).
- `UpdateServiceHandler::SendRequest` at `0xcb38` selects `threadMain_CheckService` (`0xc660`) for command `0xb` and `threadMain_UpdateService` (`0xc8a0`) for command `0xc`. The function-pointer selections at `0xcbf8` and `0xcc14` resolve through the module GOT to those named functions.

In the update worker:

1. It calls `BIVLServiceUpdater::SetupServiceUpdate()` at `0xc8f8`.
2. It performs several backend requests and invokes `BIVLCertificateUpdater::UpdateCertificate()` at `0xc9b8` on the appropriate path.
3. It checks for empty service lists, then calls `GetResources()` at `0xcad8`.
4. It calls `UpdateServiceList()` at `0xcae8`.

`UpdateServiceList()` at `0x1ea48` updates both icon types, obtains the service list from `BIVLServiceDB`, builds local categories, and calls `BivlLocalListParser::Update_LocalServiceList` at `0x1ec94` with directory `lfxroot:bivl/` and filename `service_list.xml`. `SetupServiceUpdate()` at `0x1dbc8` calls `Parse_LocalServiceList` at `0x1dc04` using `lfxroot:bivl/service_list.xml`, and creates `lfxroot:bivl/img/`. These path literals resolve through PIC base `0x7aa18` to VAs `0x5c930`, `0x5c940`, `0x5c8b4`, and `0x5c830`, respectively. This is concrete generation of local service data, so deleting static service entries alone can be undone by later service-list regeneration.

## Suppression candidates for a future disc-only build

These are design boundaries, not validated patches:

1. Prefer omitting the Lfx plugin from the **parent registration configuration**, if the parent trace finds a separate registration record. Preserve plugin readiness and the other core plugin registrations.
2. If retaining the plugin for shared menu infrastructure, suppress the specific online-category AddPlugin calls and their paired cleanup handles coherently, while preserving core Video/Settings plugins.
3. Disable the originating service-check timer scheduling and callback-driven restart, rather than making backend requests fail after UI state has already entered a waiting state.
4. Guard all updater launch entries, including Easy Setup and message routes, with an explicit offline/unavailable completion path. A default-list edit alone covers only one route.
5. Keep payloads present until registration, readiness, menu selection and callback completion behavior have been tested. Preserve firmware-update capability separately; `vSoftwareUpdate` is distinct from the BIVL service-list updater and should not be disabled just because it contains the word update.

Shared libX2/Lfx service objects also connect Playback/Config/GraceNote interfaces. The present evidence does not authorize removing those objects or changing all generic app-manager calls. Boot timing and actual method invocation remain unobserved.

## Evidence files

`service_trace.py` is the local static ELF/symbol/disassembly helper. Focused disassemblies and JSON call/literal records are in sibling directories named after the analyzed ELF. Parent `menu_elf.py` independently provides relocation-aware helpers. The simple ARM PLT-order assumption in service_trace should be cross-checked against relocation resolution before relying on a specific imported call; key local calls and resolved URI strings do not depend on that assumption.
