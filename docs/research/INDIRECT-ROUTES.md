> Historical research note. Status and commands describe the original investigation stage; see [current project status](../../README.md) and [current build instructions](../build.md). Local scratch references may not be included.

# Bounded indirect-route audit: additional optional-feature routes

Static/offline analysis only. No firmware/device execution, binary patches, image installation or external communication. This extends `menu-followup/launch/findings.md` and the earlier Lfx/service-updater report; it does not replace their lifecycle or process-launch evidence.

## Census and exact coverage

`inventory_routes.py` visited **1,816 files** in the supplied extracted normal rootfs. It found **367 ELF files**, parsed **366 ELF32 little-endian ARM files**, and recorded zero parsing errors for that class. One nonmatching ELF (`lib/liblirc_client.so.0.2.1`) is explicitly listed in `skipped-elfs.json`.

The final targeted census records **39 matching function symbols, 59 exact delimited string occurrences, 98 immediate ARM BL calls, 111 immediate ARM B/BL branches, and 8 matching ELF relocations**. `inventory.json` binds the 366 parsed artifacts to SHA-256 identities. `target-symbols.json`, `target-strings.json`, `direct-calls.json`, `target-branches.json` and `target-relocations.json` retain individual addresses. Function-name regex and string-token list are in the script, making the boundary reviewable rather than claiming an unbounded call graph.

Targeted functions cover Playback optional start APIs, Browser service start, BBC start, middleware browser init, Skype CLI resume, Vudu process stub, selected resume events, AMB start/resume and known Lfx dispatcher/updater helpers. Immediate branch scanning includes tail B and conditional B instructions in executable PT_LOAD segments, resolving imported targets through actual PLT/GOT relocations. It does not resolve BLX-register, computed pc loads, arbitrary function pointers, Thumb/BLX-immediate instructions, dynamically constructed names, IPC arguments or every possible launcher name.

`probe_routes.py` conservatively searches symbol-bounded ARM instructions in seven candidate X2 modules for PIC app-name references. Those output records are explicitly candidates; selected functions were then manually reviewed. Linear propagation is not a control-flow proof. Script/reference scanning found only the browser/vudu scripts' own diagnostic echo text for the selected shell-launch tokens; this is not a claim that every textual payload command was searched.

`additional-routes-contract.json` replays the smallest reviewed anchors for the findings below. **PASS: 50 claims across 7 source-hashed artifacts**, saved in `additional-routes-replay.json`. All original artifacts remain unchanged.

## Confirmed additional routes

### Separate Browser service → BBC launch

The native `pbk_browser_start` entry is not the only browser API. `bdpprog` exports a separate Browser service:

* `Browser::browser_start(...)` `0x1620a78` calls plain `browser_start` at **BL `0x1620b0c`**.
* Plain `browser_start` is a 4-byte tail branch at **`0x861890` → `sony_bws_bbc_start` `0x72ac1c`**.
* That BBC native function directly calls `x_browser_init` at `0x72af24`, before its AMB resume call at `0x72af48` (previous report). Skipping BBC native registration alone does not prevent this earlier external-browser initialization path.
* Both Browser IPC server dispatchers reach the wrapper: calls at **`0x161f4f0`** and **`0x161fc5c`**.
* Wrapper output completion is boolean `Ph`: **`0x1620b24` stores returned r0 as a byte through the saved output pointer**. Future disabled-feature handling must preserve that completion, just as the Playback wrappers preserve `Pi`; no invented disabled enum is needed.

This is a confirmed bypass of a gate limited to Playback's `pbk_browser_start`. It is not proof of remotely reachable invocation: transport exposure, client registration, arguments and runtime model state remain unobserved.

### Direct middleware browser CLI initialization

Anonymous helper **`0x16aa344`**, containing source literal `src/mw/network/browser/browser_cli.c`, constructs a font/init block then calls **`x_browser_init` at `0x16aa40c`**. It bypasses both Playback's start API and AMB app-name registration. Its installed command-table reachability has not been fully resolved. Its existence is a reason to account for the middleware launch boundary if the goal includes suppressing all shipped optional-browser starts; it is not a reason to change generic AMB/core playback.

### Favorites can launch updater, browser and native-app launcher

In `BivlFavorite.rel`, `BivlFavoriteWnd::launchAppli` `0x9300` contains its own feature dispatch, separate from `xMB_Plugin_Lfx`:

* **`BL 0x956c` → `launchUpdater` `0x7594`**. This helper resolves `BIVLServiceUpdater` through app-manager **+`0x58` at `0x75ec`**, then launches through **+4 at `0x7608`** with a 0x38c-byte parameter block.
* Selected favorite `ui_bundle == X2://BROWSER` (compare at `0x9644`) resolves **`SonyBrowser` at `0x9660`**. `X2://NATIVE_APP` (compare `0x971c`) resolves **`BivlLauncher` at `0x9738`**. They join the existing status-dependent launch path, including **+4 dispatch at `0x96bc`** and updater routing when the service status requires it.
* The method checks list/network/product/EULA/service-state conditions; it is not unconditional launch. Upstream UI message dispatch includes indirect edges not resolved by this pass.

Therefore removing the Lfx XMB row or guarding only `XmbPluginLfx::vLaunchServiceUpdater` does not close the favorites updater/launcher path.

### Gracenote/BIVL search can launch BivlLauncher

In `xLfxBivlStub.rel`, `BivlStubGracenote::launchSearchService` `0x2a54` searches the stored service array for a matching request. It distinguishes `X2://IVG1` from `X2://NATIVE_APP` via relocation-backed pointers at `0x132f4` → string `0x87ec` and `0x132d4` → `0x87f8`.

The native-app branch selects `BivlLauncher` (string `0x88b0`), resolves it through **app-manager +`0x58` at `0x2c94`**, resolves `xMBar` at `0x2ba0`, and invokes the saved **app-manager +4 callback at `0x2bdc`** with 0x384-byte parameters. This is an additional feature route if Gracenote/BIVL search remains available. The complete caller/IPC binding to this method is indirect and was not established here.

### Shipped service-test plugin has dynamic app-name launch

`xMB_Plugin_ServiceTest.rel::HandleItem` `0x284c` handles event 6 after bounds checks, reads a selected test item's app-name field, resolves it through +`0x58` at `0x2990`, and has +4 launch calls at `0x29f8`, `0x2ac4` and `0x2bfc`. Its shipped tables include optional apps such as PseudoVuduPlayer, SonyBrowser, SonyVudu and BIVLServiceUpdater. This is a compiled route in the shipped normal-rootfs contents, **not proof that the service-test plugin is registered in the normal consumer UI**. Parent registry policy must classify it separately from ordinary user routes.

### AMB resume callers bypass optional Playback start checks

`skype_resume_from_cli` `0x75687c` resumes the literal `SKYPE` directly at **`0x7568a4`**, bypassing `pbk_skype_start` readiness checks. Callers include `_psesony_skype_cli_resume` at `0x6f1ae8` and a Skype CLI handler (`skype_cli.c`) at `0x7308c0` / `0x7308f4`; the latter resumes after both internet-check branches, with a warning on one branch.

Generic AMB CLI handlers at `0x7b4f50` and `0x7b4fa0` copy argv[1] (up to 16 bytes), require `a_amb_get_register_info(name)` nonnull, then call resume at **`0x7b4f90`** or start at **`0x7b4fe0`**. They are general manager facilities, so they must not be globally disabled for a disc-only policy. Omitted optional native registration closes these name-dependent routes; start still means native initialization rather than external payload launch, as previously proven.

A SonyBwsAdapter CLI helper (`0x80216c`) either calls `browser_start` at `0x8021c0` / `0x8021f8` or directly resumes `BROWSER` at `0x80221c`, selected by a native mode byte. This provides another entry to the separately identified BBC service path.

## Candidates resolved as non-launch evidence

* **NetworkSettings** feedback `gotoWindow` `0x1e808` resolves `BivlNetworkCheck` at `0x1e8a4` and `BIVLServiceUpdater` at `0x1e8c0`. For OK, easy-setup mode and an existing `lfxroot:bivl/service_list.xml`, it compares the recorded caller app ID to those IDs and sends **SettingsMessageGroup event 0xd02 at `0x1e9f8`**, then terminates NetworkSettings. This is a caller-return/notification route, not a direct updater launch. Downstream message handling remains indirect.
* **xLfxBivlBridging**'s updater message handler `0x1e0c` reads message field +8 and writes state 0/1 to object +`0x3c` at `0x1ec4`/`0x1eec`. It does not itself launch updater or payload. Its `CheckLaunchCondition` consults that state alongside network/EULA/service status.
* **LfxVideoPlayer** `OnInitGui` and **WebBrowserVideoPlayer** `SetParams` look up SonyBrowser app IDs to compare with caller/content identity and set playback state. `SetParams` lookup `0x1c7f4` is followed by equality comparison; it is not a startup call.
* **a_app_post_resume** direct AMB calls reviewed here target the real firmware-upgrade app `upg`/system home behavior; they do not justify disabling this core resume/repair function.
* Raw equal-address pointer searches for named functions can hit ELF symbol metadata. The raw pointer-candidate files are not registration proofs and are deliberately not used as confirmed launch edges.

## Policy implications and remaining limits

The previous paired feature-native clear/init/register/start skips remain useful for avoiding initialization costs and closing name-dependent AMB routes. Feature API guards must cover both Playback and the separate Browser/BBC service, and preserve native/wrapper result completion. Generic manager, callback and IPC facilities are shared with disc/core functions; a blanket suppression is not warranted by this audit.

Lfx updater policy must account for its existing timer/refresh chain, favorites and search-service entry points. Closing UI registration alone does not establish that exported IPC services are absent or that updater command 0xb/0xc cannot be issued through a retained service interface. This pass did not enumerate every caller supplying a computed SendRequest command, simulate callback lifetimes, prove transitive runtime reachability, measure boot-time work, or validate any disabled-feature implementation.

Completeness is bounded to this extracted normal rootfs, the explicit symbol/token patterns, supported ARM immediate branches and selected manually reviewed indirect routes. Other firmware partitions, compressed runtime-generated state, network-delivered service data and arbitrary indirect targets are outside the census. No claim of exhaustive reachable-path closure is made.
