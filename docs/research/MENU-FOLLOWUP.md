> Historical research note. Status and commands describe the original investigation stage; see [current project status](../../README.md) and [current build instructions](../build.md). Local scratch references may not be included.

# Sony BDP-S580: resolved menu lifecycle and native launch bypasses

This follow-up addresses the previously unresolved list consumer, `wait=1`
completion contract and alternate player launch paths. All findings come from
static inspection of the supplied M07.R.0631 normal filesystem. No firmware was
executed, patched, installed or deleted.

The later physical validation report records the standalone xDb and SquashFS
rewrite, the broader route inventory, and the remaining device checks.
[Physical validation report](<original-workspace>/outputs/sony-bdp-s580-physical-validation.md)

The exact registration consumer and readiness protocol are now resolved. A
correctly omitted XMB plugin row avoids both its resource queue entry and its
ready-count contribution. Separate native app startup and resume paths bypass
that registry, so the four-row omission proposal is only one part of a disc-only
configuration. The investigation now identifies narrower native controls and
existing request-completion paths rather than recommending payload removal.

## Registry consumer, root and actual application loading

The unnamed libX2 function at `0x22d728..0x22db98` reads `/xMB/category` and
`/xMB/plugin`. It calls the registry interface indirectly: table `0x460484`
contains GetString at +0x34, IteratorCreate at +0x4c, IteratorNext at +0x50 and
IteratorDestroy at +0x54. An earlier scan of direct registry callers therefore
missed this function.

Its root argument is -2. `_xRegistry_GetRootEx` at `0x23846c` explicitly maps -2
to `system`; -3 selects the mutable default root. The consumer consequently reads
the decoded `/system/xMB/...` entries independently of SetDefaultRoot. The shipped
database declaration points to `boot:hsinchuReg.xdb`. Initialization can construct
a model-specific `-<modelname>.xdb` filename. Only `hsinchuReg.xdb` was found in
the inspected normal filesystem; the active runtime model-name selection has
not been observed.

The reviewed iterator/value-read wrappers use one active `_pDb`. No fallback to
a second database appears at that layer. Later database replacement, registry
mutation and lower-level lookup behavior remain outside this bounded result.

The consumer parses semicolon-separated resource descriptors, sums decimal
`wait` values and appends resource names to lists through `0x22cf00`. That helper
deduplicates/appends nodes; it does not load the module.

Mainloop callback `0x22e894` invokes the consumer at `0x22e8d4`. The consumer
publishes its expected count before returning. Subsequent startup processing
marks a new node as queued at `0x22fbcc`, calls `xApp_Queue` through app-interface
+0x40 at `0x22fbdc`, and later polls `xApp_GetAppByFilename` through +0x10 at
`0x22fb44`. The interface method identities are established by ELF relocations,
not guesses from slot numbers. Loading the PRML then selects its native module.

## Readiness contract and the proposed omissions

| Step | Static evidence |
|---|---|
| Parse each matching wait value | `strtol` at 0x22dadc, accumulator add at 0x22dae0 |
| Publish expected count | `xMB_BroadcastMessage(0x64,count)` at 0x22db7c |
| Store count | `SetNumPluginToWaitReady`, field +0x17c, at 0x2fa784 |
| Report a ready plugin | `BroadcastPluginReady` sends 0x66 at 0x2fb458..0x2fb464 |
| Receive ready message | dispatch at 0x2f8754 / call at 0x2f8ae8 |
| Record arrival | `AddReadyPlugin`, count field +0x170 at 0x2fa8cc |
| Complete | exact equality at 0x2fa8ec, virtual +0xbc at 0x2fa900 |
| Announce completion | base `OnAllPluginReady` sets flag 0x40 and sends app-state message 0x33 |

The setter completes immediately for zero expected plugins. For a nonzero count,
it only stores the expectation; the ready-arrival path performs the equality
test. The observed order—publish the count before queueing—avoids depending on a
late count setter to reconcile already-arrived notifications.

The inspected ready-arrival path appends IDs without an explicit duplicate-ID
search. Extra arrivals can count toward completion; notifications after the
all-ready flag is set are ignored. The xMBar primary vtable routes +0xbc to its
override, which tail-calls the base all-ready implementation.

All 16 shipped plugin rows have `wait=1`. Omitting browser `/plugin/50`, Skype
`/plugin/53` and Lfx `/plugin/10` therefore changes the queue from 16 to 13 plugins
and the expected count from 16 to 13. Omitting `/category/10` removes the Lfx
category separately. Core Video, Settings, Buda and VideoExplorer are retained;
Music/navigation remain in the initial proposal as previously documented.

Three tempting changes do not provide the same behavior:

- Deleting a resource or returning before its ready notification leaves its
  retained `wait=1` contribution unmet.
- Changing only `wait=1` to `wait=0` still queues the resource and can allow early
  completion as ready messages arrive.
- Faking extra ready notifications can satisfy a numeric count before the
  required plugins have initialized.

Browser and Skype initializers tail-call the shared ready routine at module
addresses `0x2414` and `0x2798`; Lfx calls it at `0x5e4c`. Tail branches matter:
scanning only BL instructions misses the browser and Skype completion edges.

## Native initialization and launch paths outside XMB registration

`bdpprog`'s `application_notify(2)` has independent native initialization,
registration and synchronous-start blocks:

| Native feature | Init call | Register call | Synchronous start call |
|---|---|---|---|
| Browser | 0x7ae598 | 0x7ae5a0 | 0x7ae5b0 |
| BBC browser | 0x7ae5e8 | 0x7ae5f0 | 0x7ae600 |
| RUI browser | 0x7ae638 | 0x7ae640 | 0x7ae650 |
| Vudu | 0x7ae758 | 0x7ae760 | 0x7ae770 |
| Skype | 0x7ae7bc | 0x7ae7c4 | 0x7ae7e0 |

Skype's block additionally checks `d_md_support_skype()` at 0x7ae794 before
initializing it. Core playback's register/start calls at 0x7ae550/0x7ae560 must
remain intact. `x_pre_browser_disk_init` at 0x7ae7f8 is separate storage setup;
its initialized-byte warning later is not a launch denial.

These blocks are independent of the XMB keys. The same enclosing function
initializes BD+/core playback and other agents, so a global early return would
affect core operation. Any later suppression must isolate the per-feature
init/register/start block and guard calls that otherwise assume its agent exists.

AMB start and resume are different lifecycle operations:

- `a_amb_sync_start_app` sends command 1. The app-manager handler routes this
  through helper `0x7b09e4` to `c_app_start` at `0x7b0b1c`. Start creates app
  infrastructure and sends internal message 0, invoking the initialization
  callback from registration structure +0x1c.
- Resume sends command 2, routes through helper `0x7b27a8` to `c_app_resume` at
  `0x7b2a14`, and uses internal message 3 to invoke the resume callback at
  registration structure +0x28.

Initialization can create widgets, timers, configuration and IPC/app threads.
It is not the same as launching an external payload process. Vudu's resume
handler reaches `init_vudu_stub` and `/usr/local/bin/vudu.sh`; Skype's resume
handler contains a conditional external `ipcd_exec` launch. Browser process setup
is reachable through ordinary browser, BBC and RUI integration. These are
concrete alternate routes, not proof that every possible indirect route has been
enumerated.

Existing Playback request wrappers provide result completion. The native result
is stored through the caller's `Pi` output at `0x8d5884` for Vudu, `0x8d5a08` for
Skype and `0x8d5d84` for browser. Native methods already return failures such as
not-ready/active, switch failure and rollback failure; browser also rejects a
null URL, and Skype has a network-failure return. No distinct disabled-feature
error code was established.

A future feature gate belongs before native feature initialization/launch work,
using an existing failure path and retaining the wrapper's result signaling.
A bare return from the outer wrapper can leave its output unwritten. Shared
Playback, AMB and application-manager implementations must stay intact.

There is an additional reason to pair registration suppression with native entry
guards: Vudu, Skype and browser start APIs ignore the result of
`a_amb_resume_app`, then return success. Vudu overwrites r0 with zero at 0x727b28,
Skype at 0x7b699c and browser at 0x723d00. Merely omitting the native registration
can therefore make a request report success despite a missing agent. A feature
guard must act before function-switch/state changes, with the existing result
wrapper still completing the request.

The XMB/native bridges also have concrete dispatch gates. Browser and Skype item
handlers require event 6; their launch helpers require a closed tray and dispatch
app IDs 0x3c and 0x11. BivlLauncher independently recognizes `BBC_BROWSER` and
`vudu`, resolving SonyBrowser/PseudoVuduPlayer before requesting startup.
PseudoVudu, PseudoSkype and PseudoWebBrowser reach Playback stub virtual slots
+0x6c, +0x70 and +0x74. With the primary stub vptr at its vtable symbol +8, those
resolve to `pbk_vudu_start`, `pbk_skype_start` and `pbk_browser_start`. This is an
IPC/stub boundary; dynamic endpoint binding and argument validity remain runtime
conditions, not direct BL edges proved by the vtable alone.

## Service updater controls remain separate

The earlier updater trace remains applicable: Lfx can launch
`BIVLServiceUpdater` through Easy Setup, menu callbacks, selected-service dispatch
and message dispatch. Its timer check issues command 0xb; callbacks can restart
that timer. The updater issues 0xc, and the backend can rewrite
`lfxroot:bivl/service_list.xml`.

Parent Lfx row omission avoids the observed XMB queue/init path and its refresh
setup there. It does not prove that another app-entry route cannot instantiate
Lfx or the updater. If Lfx integration is retained, both refresh scheduling and
callback-driven restarts need coverage, along with all four updater routes and
valid request completion. Generic static placeholder XML is not the sole service
list. Firmware updating remains a different feature and must be retained.

## Tool changes and validation

The updated toolkit adds three standard-library tools and a reviewed manifest:

- `menu_plan.py`: binary xDb reader and logical-plan linter. It checks node
  generations, parent/extension links, stale proposal locators, protected core
  entries, retention conflicts and ambiguous wait values. It calculates the
  16-to-13 queue/count change. It does not write xDb.
- `elf_contract.py` with `menu-contract.json`: verifies pinned artifact hashes,
  reviewed PIC strings, relocated interface pointers, ARM direct/tail branches
  and selected instruction bytes. It resolves PLT calls through GOT relocations
  rather than assuming PLT entry order. It does not infer runtime reachability.
- `validate_menu.py`: corpus checks and negative cases for both tools, including
  wrong artifacts/call targets, corrupt/cyclic registry structures and unsafe
  logical omissions.

The manifest, replay result, plan report, native/consumer evidence and exact test
counts are saved with the updated toolkit and evidence archive. The previous
PRML/SquashFS tools retain their fixed-layout constraints and changed-package
integrity gate. No payload or firmware image is included in the tools ZIP.

Recorded checks pass: **156 reviewed anchors across 9 hashed artifacts**, all
**669 registry nodes**, expected count **16 to 13**, and **19 rejected invalid
cases**. These are host-side evidence/plan tests, not player execution tests.

REA's retained export inventory independently confirms the three named
readiness methods and addresses; evidence ID
`ev_957cfc137a002976b8219f26dc8ecb79439d8887de909427d5da2255fe848362`.
Behavioral conclusions come from the reviewed ARM instructions and resource
relationships, not from exported names alone.

## Remaining boundary

The previously missing static consumer and ready/count links are resolved, and
named native bypasses plus request-result paths are documented. A tested binary
xDb writer, complete indirect-call reachability, active runtime model/database
selection, later registry mutation, safe update acceptance/recovery and actual
DVD/Blu-ray performance remain unresolved. The early initrd is still opaque.

No installation is justified by these host-side checks alone. The result is an
address-backed control plan and reproducible tooling for the next offline edit,
with application payloads retained.
