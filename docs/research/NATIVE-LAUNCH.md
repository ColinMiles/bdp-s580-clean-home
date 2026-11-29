> Historical research note. Status and commands describe the original investigation stage; see [current project status](../../README.md) and [current build instructions](../build.md). Local scratch references may not be included.

# Native launch follow-up (static/offline)

The XMB registry is not the only registration layer. `bdpprog` explicitly initializes, registers and starts native AMB application threads for browser variants, Vudu and optionally Skype inside `application_notify`. This does **not** demonstrate that the external browser/Vudu/Skype payload processes run at initial startup. AMB start and resume are different commands, with different callback slots; process execution is on the resume paths traced below.

No target executable was run. No player, firmware image or shared helper/output was modified. Disassembly uses ARM ELF virtual addresses; module addresses are relative to that ELF's load bias. `launch-contract.json` binds all anchors to artifact SHA-256 identities. Replay with the parent's `elf_contract.py` passed **98 claims across 8 artifacts**, saved in `launch-contract-replay.json`. The contract verifies reviewed bytes, calls, pointers and strings; semantic interpretation remains the analyst's responsibility.

## Native application registration, independent of XMB rows

`application_notify` is `0x7adc6c`, size 3436. At `0x7adc70` it compares argument 0 with 2 and branches away at `0x7adc78` unless equal. Meaning/runtime timing of that notification enum has not been independently proven. The same branch initializes core playback and BD+ components, so it must not be disabled wholesale.

| Native feature | Registration structure | Init BL | Register BL | Synchronous start BL |
|---|---:|---:|---:|---:|
| Browser | `t_browser_amb_reg_info` `0x24b9828` | `0x7ae598` → `a_browser_init` `0x7fc144` | `0x7ae5a0` | `0x7ae5b0` |
| Sony BBC browser | `t_sonybwsbbc_amb_reg_info` `0x24b96c8` | `0x7ae5e8` → `a_sonybws_bbc_init` `0x727db4` | `0x7ae5f0` | `0x7ae600` |
| Browser RUI | `t_browser_rui_amb_reg_info` `0x24b9a38` | `0x7ae638` → `a_browser_rui_init` `0x85ff4c` | `0x7ae640` | `0x7ae650` |
| Vudu | `t_vudu_amb_reg_info` `0x24b9f08` | `0x7ae758` → `a_vudu_app_init` `0x724e58` | `0x7ae760` | `0x7ae770` |
| Skype | `t_skype_amb_reg_info` `0x24b9c48` | `0x7ae7bc` → `a_skype_init` `0x72b3b8` | `0x7ae7c4` | `0x7ae7e0` |

Register calls target `a_amb_register_app` `0x7b462c`; start calls target `a_amb_sync_start_app` `0x7b4470`. Skype additionally requires `d_md_support_skype()` (`BL 0x7ae794`) nonzero, tested at `0x7ae798`/`0x7ae79c`. Each structure is cleared to 176 bytes before its init routine. Register/start failures flow to shared handling at `0x7ae7fc`. Core playback's register/start calls at `0x7ae550`/`0x7ae560` must remain intact. The final `x_pre_browser_disk_init` at `0x7ae7f8` is separate browser storage initialization, not evidence of external browser process launch.

Candidate semantics for future source-level work: feature-specific conditions should bypass each disabled feature's **whole clear/init/register/start unit**, maintaining the success-state register/local values expected at its continuation. Do not make `a_amb_register_app` return a fabricated success or failure globally: the former leaves absent objects followed by start, the latter enters the shared failure path. Keep `app_mngr`, AMB and core playback unchanged. Browser BBC and RUI must be considered alongside the normal browser.

## Resolved AMB start versus resume lifecycle

1. `a_amb_sync_start_app`: `0x7b4494` sets command 1; `0x7b449c` sets sync flag 1; `B 0x7b44a4` → helper `0x7b43b4`. This finds the registered app name using `0x7b436c`, then sends through `0x7b4008`; `BL 0x7b405c` → `c_app_send_msg`.
2. Native `app_mngr` receiver is `0x7b2cf0`, installed at registration callback +`0x2c` by `a_am_init`. Its jump table begins `0x7b2d0c`: AMB command 1 goes to `0x7b2d5c`, `BL 0x7b2d60` → helper `0x7b09e4`. This calls `c_app_start` at `0x7b0b1c`, passing `registration+0x1c` (`ADD 0x7b0af4`).
3. `c_app_start` → `x_app_start` at `BL 0x1199b88`. `x_app_start` creates message queue/AEE app context and posts internal message 0 at `BL 0x1199728`. Its message-loop entry is `0x1199768`; table `0x11997dc` maps message 0 → `0x1199990`. The actual initialization dispatch at `0x11999bc` is `ldr pc,[r6]`: callback index 0, native registration +`0x1c`.
4. `a_amb_resume_app` `0x7b4af4` instead builds a 152-byte request, calls `0x7b45f0`, which sets **AMB command 2** (`0x7b461c`). AMB table entry `0x7b2d10` dispatches it to `0x7b2d68`; `BL 0x7b2d90` → `0x7b27a8`; this can first start an absent app and then calls `c_app_resume` at `0x7b2a14`.
5. `c_app_resume` at `0x1199b1c` → `x_app_resume` `0x1199384`, which posts **internal message 3**. Message-loop case 3 begins `0x11998c4`, skips if the local resumed flag `fp` is already nonzero, and dispatches at `0x11998f4` with `ldr pc,[r6,#0xc]`: native registration +`0x28`. Successful resume sets that local flag to 1. This is separate from initialization callback index 0.

Native callback slots established directly by initializers:

| Feature | Registration +`0x1c` init | Registration +`0x28` resume |
|---|---:|---:|
| Browser | `0x7fcd1c` | `0x7fc978` |
| Vudu | `0x7254ec` | `0x7250a4` |
| Skype | `0x72b7f8` | `0x72b50c` |

The init callbacks initialize widgets/views, config callbacks, timers and native IPC. Vudu's init callback calls `vudu_app_app_init_event` at `0x725594` and `init_vudu_app_mgr` at `0x7255a0`, which initializes native queue/thread handling; it does not call `init_vudu_stub`. Browser init calls `browser_app_init_event` at `0x7fcde4`; that reads/defaults the saved start URL and registers config/warning callbacks. Skype init calls `skype_app_init_event` at `0x72b98c`; that creates a native timer. These are plausible initial-load costs, without a measured time/RAM figure.

## Actual launch gates and result completion

**Native entry APIs bypass XMB row lookup.** `pbk_vudu_start` `0x727a98` has model-3 function-switch readiness and rollback guards; on success it resumes `vudu_agent` at `BL 0x727b24`. `pbk_skype_start` `0x7b6940` rejects an already-active app, checks model-3 readiness, and requires `a_skype_network_is_ready()` nonzero before resuming `SKYPE` at `BL 0x7b6998`. `pbk_browser_start` `0x723a60` rejects null URL and model-3 readiness/rollback failures, then chooses `BROWSER_RUI` versus `BROWSER` by mode at `0x723ce8` and calls resume at `0x723cf4`. No XMB registry-row check was found within these entry functions.

**Vudu payload:** native resume wrapper `0x7250a4` requires the initialized byte at `0x22f7434` nonzero and calls `vudu_app_app_resume_event` at `0x7250dc`. That event calls `init_vudu_stub` at `0x72687c`. Stub `0x725bb0` forks at `0x725bd8`; only child (`fork` result 0, guard `0x725c10`/`0x725c18`) executes `/bin/sh /usr/local/bin/vudu.sh` at `0x725c44`.

**Browser payload:** resume wrapper `0x7fc978` requires its initialized byte (`0x2300e22`) nonzero, calls resume event at `0x7fc9b0`, then reaches `browser_ipc_register` at `0x7fcaa8`. That function calls `x_browser_init` at `0x7feba4`; RUI calls the same API at `0x7a63bc`, and Sony BBC's `sony_bws_bbc_start` calls it at `0x72af24`. `x_browser_init` `0x131777c` prepares IPC/semaphore and validates at least one configured font before calling the anonymous helper `0x1317478` at `0x13178bc`. The helper forks at `0x13174bc`; only child enters the script execution block. Input byte +`0x1c` chooses `/usr/local/bin/browser.sh` (`execl 0x1317554`) versus `browser_nosafe.sh` (`execl 0x1317578`). The disk-initialized byte check in `x_browser_init` merely emits a warning when zero; it is not a deny-launch gate.

**Skype payload:** resume wrapper `0x72b50c` checks its native initialized byte and calls `skype_app_resume_event` `0x748cf0` at `0x72b594`. The event's external-agent section at `0x748f84` reads `__AUTO_START_AGENTS` `0x222d368`, compares with 1, and skips to `0x749218` unless equal. That section builds commands through `/usr/local/bin/mtk_exec` for `skypevideohost` and `skypeaudiohost` and calls `ipcd_exec` at `0x748ff8`/`0x749048`; subsequent logic considers `SKYPE_DEBUG/StartSkyhost.sh` and further Skype-host setup. This flag concerns agents during Skype resume, not all player startup.

**Existing caller result path must complete.** CPlayback wrappers preserve a separate operation result through `Pi`:

| Wrapper | Native call | Incoming result pointer | Native result write |
|---|---:|---|---:|
| `CPlayback::pbk_vudu_start(int*)` `0x8d57a4` | `0x8d57f8` | r1 → `[sp+0x14]` | `0x8d5884`: `str r6,[r3]` |
| `CPlayback::pbk_skype_start(int*)` `0x8d5928` | `0x8d597c` | r1 → `[sp+0x14]` | `0x8d5a08`: `str r6,[r3]` |
| `CPlayback::pbk_browser_start(...,int*)` `0x8d5aac` | `0x8d5d14` | r3 → `[sp+0x1c]` | `0x8d5d84`: `str r7,[r3]` |

Native entries already use failure r0 values (-1 readiness/active, browser -2 null URL, Vudu/browser -5 rollback; Skype -12 network). A future native-entry feature guard can return an existing failure through the intact wrapper, preserving `*Pi` signaling. No dedicated disabled/unsupported enum has been established. Do not replace a wrapper with a bare return or alter generic playback dispatch.

Registration omission alone is insufficient: `pbk_vudu_start` overwrites the AMB resume result with zero at `0x727b28`; Skype does so at `0x7b699c`; browser at `0x723d00`. A missing/unregistered agent can therefore still produce a successful operation result. Pair whole per-feature startup-unit suppression with native entry failure gates before function-switch/state changes. Keep the outer CPlayback result stores intact. The parent combined evidence manifest also checks these three overwrite instructions.

## XMB/native bridge and remaining indirect edges

* Skype XMB `HandleItem` `0x322c` calls `SkypeOpen` only for item state r3==0 and stack event==6. `SkypeOpen` `0x31ec` requires `isTrayOpen()==0`, then launches app id `0x11` through interface +4 at `0x3220`.
* Browser XMB `HandleItem` `0x30a0` calls `WebBrowserPlay` only for stack event==6. `WebBrowserPlay` `0x302c` requires tray closed, builds an argument string and launches app id `0x3c` through interface +4 at `0x308c`.
* `BivlLauncher::vLaunchApp` `0x6efc` explicitly recognizes `BBC_BROWSER`, resolves `SonyBrowser` through app-manager +`0x58` at `0x711c`, and calls `RequestStartUpApp` at `0x7138`. It separately recognizes `vudu`, resolves the stored app name initialized as `PseudoVuduPlayer` through +`0x58` at `0x7208`, and requests startup at `0x7230`. These are routes in addition to the browser/Skype XMB rows.
* PseudoVudu `OnInitGui` → `SetStartPlayback` at `0x1b50`; final dispatch `0x1e50` uses interface +`0x6c`. PseudoSkype `OnInitGui` → `SetStartPlayback` at `0x5798`, with parsed `request=startup` and demander rules, then interface +`0x70` at `0x60a8`. PseudoWebBrowser similarly calls its startup parser at `0x5bec` and interface +`0x74` at `0x6e84` after URL/request rules.
* These slots match the primary `xXIF_CStubPlayback` vptr (`_ZTV18xXIF_CStubPlayback` in `libX2.so`, symbol `0x456f68`, primary vptr address `0x456f70`): vptr offsets +`0x6c`/`0x70`/`0x74` correspond to vtable-symbol offsets +`0x74`/`0x78`/`0x7c`, with relocation-backed targets `pbk_vudu_start`, `pbk_skype_start` and `pbk_browser_start`. The interface is an IPC/stub boundary; the report does not turn that into a direct BL or claim whole-program reachability. Dynamic instance binding, IPC runtime availability, alternate symbolic callers, launcher argument validity, model flags and timing remain runtime-dependent.

The existing separate Lfx/service-updater report remains applicable: disabling native start APIs alone does not suppress Lfx registration, refresh timers or service-list regeneration. Preserve disc playback and real firmware-update components while addressing these independent optional-service paths.
