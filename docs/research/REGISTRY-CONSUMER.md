> Historical research note. Status and commands describe the original investigation stage; see [current project status](../../README.md) and [current build instructions](../build.md). Local scratch references may not be included.

# Exact xMB registry-list consumer

Source: normal filesystem `/usr/local/lib/libX2.so`; SHA-256 `9aefe5f671c036fc59f6a64f523b3d7e61eaf0f5ca6add912e2a39d463d9c99c`. No target code was executed and no firmware was modified.

## Consumer and keys

The unnamed ARM function at ELF VA `0x22d728..0x22db98` is the registration-list consumer. It uses PIC base `0x4575f8`; four literal additions are checked directly by `menu_consumer_evidence.py`:

| Literal site | Result |
|---|---|
| 0x22dba4 | `/xMB/category` at 0x35b898 |
| 0x22dbac | `order` at 0x35b8a8 |
| 0x22dbb0 | `/xMB/plugin` at 0x35b8b0 |
| 0x22dbb4 | `wait` at 0x35b8bc |

The registry root argument is `mvn r0,#1`, i.e. -2. The consumer's literal path is `/xMB/plugin`; -2 explicitly resolves the `system` root, producing the logical `/system/xMB/plugin` path. This does not depend on the mutable default-root setting; see the bounded root follow-up below.

`___xmb_indexfunc_0` first loads `xFw/xFw` and `xRegistry/xRegistry`, then saves the registry interface in the xMB global block at +0x18 (0x22dc88..0x22dca0). The registry interface table at VA 0x460484 is independently mapped by ELF relocations: +0x34 GetString, +0x4c IteratorCreate, +0x50 IteratorNext, +0x54 IteratorDestroy. This explains why scans for direct registry calls missed the consumer.

Category iterator creation occurs at 0x22d788, plugin iterator creation at 0x22d998. Plugin IteratorNext is at 0x22da04; GetString at 0x22da30. The iterator filter is 0x300010. Values are split in-place on semicolons (strchr at 0x22da48); the second field, when present, is parsed with base-10 strtol and used to select the category/group via 0x22b278.

## Exact wait contract

For remaining key=value fields, strchr('=' ) is called at 0x22daac. strcmp against the PIC-resolved `wait` string occurs at 0x22dac8. Matching values are converted with `strtol(...,base=10)` at 0x22dadc and added to accumulator r7 at 0x22dae0. Thus a `wait=1` entry contributes one to a numeric sum; this is not merely a boolean existence test.

At 0x22db78 the consumer sets r0=0x64; r1 has been set to r7 at 0x22db6c. The call at 0x22db7c resolves through PLT 0x13f92c to `xMB_BroadcastMessage`. The expected readiness count therefore comes from the plugin registry entries actually iterated.

The consumer appends each resource string through helper 0x22cf00 (plugin call at 0x22db04). That helper allocates a 0x114-byte list node and zeroes +0x100/+0x104/+0x108/+0x10c/+0x110; it is an append/dedup operation, not a module loader. Category rows additionally use +0x108/+0x10c for parsed ordering metadata.

## Ordering before application loading

The main xMB callback at 0x22e894 is registered by `___xmb_indexfunc_0` at 0x22dd64 (phase 0, priority 0xc8). It calls the registry consumer at 0x22e8d4, gated by the initialization-needed field at state +0x18 and available callback interface at +0x5c. Only after the consumer returns does it inspect the startup registration lists (0x22e8dc onward).

The plugin pending list is processed at 0x22fa6c onward. For a pending resource with +0x100 zero, it tests node +0x104 at 0x22fb2c. On the first pass, +0x104 is set to 1 at 0x22fbcc and its resource string is passed to interface slot +0x40 at 0x22fbdc. On later passes it polls slot +0x10 at 0x22fb44. A successful poll moves the node from pending to registered lists at 0x22fb50..0x22fb80.

These method names are resolved from actual relocation tables: xFw interface VA 0x45fc50 slot +0x34 is `xApp_GetInterface`, which returns app interface VA 0x45f7d8. Its +0x40 slot is `xApp_Queue`; +0x10 is `xApp_GetAppByFilename`. The count broadcast at 0x22db7c therefore precedes plugin resource queueing/polling in this callback's startup flow. The pointer is an **xApp interface**, correcting an early provisional label of DOM interface.

## Implications and limits

Removing a plugin's registry row from a correctly rebuilt registry would exclude that row from both queue creation and its wait contribution through this consumer. Deleting only the underlying resource/module leaves the wait count unchanged and risks unmet readiness expectations. A plugin's own model/feature guard and ready-message behavior remain relevant; the parent readiness trace establishes the separate count completion contract.

Static facts do not prove an edit is accepted by the updater, survives later registry population, or improves startup time. No patch, deletion manifest, rebuilt image or device change was produced. The exact consumer and ordering are now resolved within the inspected normal filesystem; earlier boot/initrd work remains out of scope for this subtask.

## Reproducibility

`consumer-evidence.json` records source identity, four PIC string resolutions, all registry/app/framework interface slots and concrete addresses. `consumer.asm.txt`, `append_node.asm.txt`, `mainloop_entry.asm.txt`, and `mainloop_startup_lists.asm.txt` contain address+raw-byte Capstone disassembly. Assertions in `menu_consumer_evidence.py` independently check the four keys and named relocation slots.

## Bounded root and database follow-up

`xRegistry_IteratorCreate` (0x237bcc) passes `_pDb` to `_xRegistry_IteratorCreate` at 0x237c14. That implementation (0x236bf0) calls `_xRegistry_GetRootEx` at 0x236c4c, passing the supplied -2 root selector. `_xRegistry_GetRootEx` (0x23846c) tests -3 at 0x238474 and -2 at 0x23848c. Only -3 takes 0x238524 to read `_iDefaultRoot` and re-enter the selector tests. The -2 case branches directly to 0x238508, copies the string `system` (PIC literal 0x238540 resolves VA 0x356880), then calls `xDb_Find` through interface +0xc at 0x2384fc with parent node 0x40. The xDb interface table VA 0x45f564 has an ELF relocation proving +0xc is `xDb_Find`. Thus changing `xRegistry_SetDefaultRoot` cannot redirect this consumer's explicit -2 argument. The default-root variable happens to initialize to -2 at VA 0x460474, but that is not the mechanism used here.

After root resolution, `_xRegistry_IteratorCreate` strips leading slashes (0x236c5c..0x236c70) and calls `xDb_Find` at 0x236ca8 for `xMB/plugin` under the resolved system node. `xRegistry_GetString` likewise uses `_pDb` (0x237eb0..0x237ed0); `xRegistry_GetStringEx` calls `_xRegistry_GetAttr`, which resolves the key and calls `xDb_GetAttr`. These reviewed iterator and value-read wrappers show one active database, with no second database fallback or overlay search at this layer.

The shipped `xReg_DEFAULT_DB` pointer at VA 0x45e7f4 (relative relocation) points to `boot:hsinchuReg.xdb` at 0x352ecc. `___xregistry_indexfunc_0` obtains this pointer, optionally substitutes the `.xdb` suffix with `-%s.xdb` using the model configuration name (0x237984..0x237a08; literals at 0x237aa0 and 0x237aa8), and calls `xRegistry_Init` at 0x237a70. `xRegistry_Init` (0x2377e0) calls `xDb_Open`, stores the returned database in `_pDb` and `_pDefault`, initializes `_iDefaultRoot` to -2, then calls `xRegistry_CreateRoot(-2)` (0x237858..0x23786c). Its second open attempt at 0x2378a0..0x2378c0 uses the same supplied path with changed open parameters; it is not a separate overlay file. Runtime model-name substitution, later mutation/replacement of `_pDb`, and lower-level `xDb_Find` behavior beyond these interface boundaries were not evaluated in this bounded follow-up.

`menu_consumer_root.py` reproduces the root string, named globals, filename literals and xDb interface relocation assertions in `root-evidence.json`; named function disassembly is saved as `*.root.asm.txt`. The source hash remains the one recorded above.
