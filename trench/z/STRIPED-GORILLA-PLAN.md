# Striped Gorilla: implementation plan

Pete's direction, 2026-12-17: build a Rust JavaScript engine modelled on Chrome's architecture and called Striped Gorilla (V8 + SpiderMonkey). It should be a novel approach, developed in segments alongside the other browser work. The target is 60x, not 42x, so that we beat Chrome. No timelines. The plan must include continuous testing that does not fill the disks.

Owner: Atlas. Lead implementer: Talos.

This file is local and is not in the public repo. See "Surprise" at the end.

## 0. What the 60x means, measured on aftermath against the pinned Chrome 148

| Benchmark | HiWave today | Chrome 148 | 60x target | Can SG alone get there? |
|---|---|---|---|---|
| MotionMark 1.3 | 289 | 12,068 | **≥ 17,400** (1.44x Chrome) | **No.** JavaScript caps the score at about 2,400 even if every other stage cost nothing; rendering is the rest of the gap. This needs SG plus the pipeline track (§9). |
| Speedometer 3.1 | 1.88 | 62.7 | **≥ 113** (1.8x Chrome) | Mostly. Speedometer is DOM-heavy JavaScript, which is where the unified heap (§4, SG5) pays. |
| JetStream 2.2 | no score | 693 | beat Chrome = **≥ 115x today's JS speed** | Only with the optimizing tier (SG7). The last measured JS gap (114x behind all of V8's tiers, jit_plan.md) is from V1.5.0 and is **stale**: master is V1.7.0, with 232 engine commits since. SG0 re-measures it first. Unless S0 closed most of it, JetStream needs more than 60x. |

So the engine's own target is **parity with V8 all tiers on the jsbench geomean** (whatever multiple of today's develop that turns out to be after SG0's re-measure) on the jsbench geometric mean, with conformance at or above today's. The MotionMark 60x is shared with the pipeline track.

## 1. Architecture: what we take from each

Striped Gorilla takes V8's execution architecture and SpiderMonkey's value representation, written in Rust from scratch. It copies no code from either. V8 is BSD-3 and SpiderMonkey is MPL-2.0, which is file-level copyleft, so do not paste SpiderMonkey source. Learning from design documents and papers is fine.

| Layer | Chrome (V8) | Striped Gorilla |
|---|---|---|
| Values | pointer tagging with Smis | **NaN-boxing** (SpiderMonkey): doubles unboxed, int32/pointer/bool/undefined in the NaN space |
| Objects | hidden classes (Maps), transition trees, in-object properties, elements kinds | the same: **Shapes** with transition trees, inline slots, elements kinds (packed SMI/double/object, holey, dictionary), prototype validity cells |
| Heap and GC | Orinoco: generational, scavenger nursery, concurrent mark, compaction | **generational**: bump-allocated nursery with a copying scavenger, mark-sweep-compact for the old generation, precise roots through handle scopes; later incremental, then concurrent marking |
| Bytecode | Ignition: register machine plus accumulator | **register plus accumulator bytecode**, compact operands, feedback-slot indices on every IC site |
| Feedback | FeedbackVector per function, mono/poly/megamorphic ICs | the same |
| Tier 1 | Ignition interpreter | **SG-I**: threaded interpreter in Rust |
| Tier 2 | Sparkplug, a baseline JIT | **SG-B: copy-and-patch baseline JIT** (novel, §4) |
| Tier 3 | Maglev and TurboFan, the optimizing tiers | **SG-O**: optimizing JIT on **Cranelift**, with speculation, inlining, escape analysis, deopt and OSR |
| Front end | V8 parser, lazy parsing, preparser | **reuse boa_parser and boa_ast** (conformance-proven) with a new bytecode compiler; lazy function compilation |
| RegExp | Irregexp, compiled to native code | **SG-Re**: backtracking regex compiled to bytecode, then to native through SG-B's stencils; per-site caching |
| Bindings | Blink IDL-generated glue, Oilpan heap separate from V8's | **one heap for JS and DOM wrappers** (novel, §4) |

*Ratios marked "today" in §5 are V1.5.0 (jit_plan.md, 11-15, Linux x86) until SG0 replaces them.*

## 2. Principles

1. **The Boa fork is the oracle.** It stays in the tree as the reference interpreter and the kill switch. Every SG tier is diff-tested against it and against the Chrome pins.
2. **Counters gate, wall-clock reports.** Every segment's exit is defined by deterministic counters: opcodes, IC hit rates, allocations, GC bytes, deopts. Wall-clock against Chrome is report-only, paired with a control run.
3. **Conformance never drops.** SG switches on by default only at test262 ≥ the fork's current result (95.15%), with the bindings suite, board 42/42, WPT 349 and SMOKE all green.
4. **Unsafe stays in a few places.** It is confined to `sg-heap` (GC, object layout) and `sg-jit` (executable memory). Both run under Miri where possible, ASan, and a GC-stress mode (collect at every allocation).
5. **No benchmark special-casing.** There is no code keyed on benchmark names or sources. Gains have to come from general mechanisms, or they don't count.

## 3. Crates

```
crates/sg-value     NaN-boxed Value, conversions
crates/sg-heap      nursery, old space, GC, handle scopes, write barriers
crates/sg-object    shapes, transitions, elements kinds, property storage
crates/sg-bytecode  instruction set, compiler from boa_ast, feedback layout
crates/sg-vm        SG-I interpreter, ICs, calls, generators/async, exceptions
crates/sg-builtins  Object/Function/Array/String/Number/Math/JSON/Map/Set/Promise/… (Intl later, see SG4)
crates/sg-jit       executable memory (W^X), SG-B stencils, SG-O Cranelift pipeline, deopt
crates/sg-regex     regex compiler
crates/sg-bench     jsbench driver, micro-ops, counters, result JSONL
crates/sg-diff      differential runner: SG against the Boa fork against the Chrome pins
```

`rustkit-js` gets an engine trait, with the Boa fork and SG behind it and selected per realm. That lets pages run on either engine and the gate compare them.

## 4. What's new

1. **One heap for JavaScript and the DOM.** Chrome keeps V8's heap and Blink's Oilpan heap apart, with traced references across them and IDL-generated glue. All of our engine is Rust in one address space, so DOM wrappers can be SG objects with shapes, and DOM accessors can be IC-cacheable native slots. Then `el.style.transform = …` becomes an IC hit and a direct store into the style struct with a dirty bit, with no shim and no binding call. The MotionMark diagnosis prices the native style-write calls and the JS shims (web_canvas.js, the style wrappers) as real cost, and Speedometer is made of exactly these calls. This is the part Chrome's architecture can't easily copy.
2. **A copy-and-patch baseline JIT (SG-B).** Each opcode's machine code is a "stencil" that rustc/LLVM compiles at build time for arm64 and x86-64. At run time we copy the stencils and patch in holes for operands, constants and jump targets. Compiling is about as fast as a template JIT, and the code is better than Sparkplug's because LLVM optimized every stencil. Nobody hand-writes per-architecture encoders, and adding an opcode means adding a Rust function. (CPython 3.13 ships this technique; no browser engine does.) SG-Re reuses the same stencils.
3. **Feedback that survives restarts.** Type feedback and baseline code are cached per script hash in the profile. On a second visit, hot functions start tiered up with warm ICs. V8 caches bytecode but not warm feedback in general. Privacy: the cache is per profile, cleared with site data, and never shared across profiles.
4. **The optimizing tier is built on Cranelift.** Our own IR (SSA with speculation guards and deopt points) is lowered to Cranelift. Wasmtime proves Cranelift's code quality and safety, so we skip building a TurboFan backend and spend that effort on the parts that matter: speculation, inlining and escape analysis.
5. **Built in from the start:** differential testing on every PR and a counters-first harness. V8 had to add both late.

## 5. Segments

Each segment is a set of PRs, red tests first. A segment ends at its exit gate, not on a date.

**JIT ordering (Pete, 12-17).** The JIT is unpaused after MotionMark fixes 1–3. SG0–SG5 contain no JIT, so they start now. SG6 and SG7 start once fixes 1–3 have landed.

### SG0: Ground
- **Baseline first.** Re-run jit_plan.md's measurements (16 workloads, every V8 tier, micro-ops, opcode counters) on **current develop (≥ V1.7.0) on aftermath arm64**, against the Node/V8 build matching the Chrome 148 pin. The V1.5.0 numbers below (9.5x, 10x, 49x, 114x) are placeholders until then. Every exit gate is re-stated against the new baseline in the SG0 PR.
- Plan in the repo. The repo is public, so only when Pete says (see "Surprise").
- `sg-bench`: the 16 JetStream workloads plus the jit_plan micro-ops, MotionMark JS-only replays, and Speedometer workloads run headless. Counters for opcodes, IC hits/misses, allocations, GC, calls and deopts. Results go to one JSONL line per run.
- `sg-diff`: corpus of the parity_oracle case files, the gen_eval_order programs, test262 language/ and the JetStream outputs.
- Fix the fork's correctness rows, because the oracle has to be right: REGEXP-LEGACY (Basic), DEPTH2 (earley-boyer), JETSTREAM-NO-SCORE (Talos, assigned today).
- Engine trait in rustkit-js; the Boa fork behind it, unchanged.
- **Exit:** a fresh baseline on develop replaces the V1.5.0 tables, all 16 workloads run on the fork, and the disk plan (§7) is installed.

### SG1: Values and heap
- NaN-boxed Value; nursery bump allocator; scavenger; old space with mark-sweep-compact; handle scopes and precise roots; write barriers; GC-stress mode.
- **Exit:**
  - GC-stress, Miri and ASan clean.
  - Allocating an object literal ≤ 2x V8 Ignition (today about 20x).
  - Splay and hash-map GC time ≤ 2x V8 Ignition, by the counters.

### SG2: Object model
- Shapes, transitions, inline slots, elements kinds, dictionary mode, prototype validity cells, property attributes, accessors, proxies at the slow path.
- **Exit:**
  - Own-property read and write on an IC hit ≤ 1.5x Ignition (today about 10x and 5.5x).
  - A method two prototype levels up ≤ 2x (today about 49x).

### SG3: Interpreter (SG-I)
- Register plus accumulator bytecode; compiler from boa_ast; feedback vectors; mono/poly/mega ICs for property access, calls, arithmetic and comparisons.
- Fast calls: arguments in registers and an inline frame, with no heap frame on a plain call.
- Generators, async, exceptions. Core builtins, enough for the 16 workloads.
- **Exit:**
  - All 16 workloads give the right results.
  - jsbench geomean ≤ 1.5x V8 Ignition (today 9.5x at V1.5.0; 8.1x on 13 common / 8.9x on all 16 at develop a52125911, Linux x86_64 vs Node 24 --jitless, Talos 12-17; arm64 + Chrome-148 V8 re-run still owed), so SG-I alone is about 6x faster than the fork.
  - sg-diff clean.

### SG4: Builtins and conformance parity, then default-on
- Port all builtins. Intl comes from the fork's ICU (icu4x) layer, kept as it is under ruling C; the shim keeps owning NumberFormat, Locale and RelativeTimeFormat.
- Bindings adapter so rustkit-bindings works unchanged on SG. Shadow mode: the gate runs the board and real-window on both engines.
- **Exit:**
  - test262 ≥ 95.15% and intl402 not below the fork.
  - Bindings, engine and engine-headless suites green under SG.
  - Board 42/42, WPT 349 with 0 lost, real-window 605, SMOKE.
  - census2x and Speedometer not worse than the fork.
  - **Then** SG becomes the default, and the fork stays as the oracle and the kill switch.

### SG5: One heap for the DOM (new)
- DOM wrappers become SG objects with shapes. Native accessor slots are IC-cacheable.
- Style, classList, dataset and attribute writes are direct stores plus dirty bits.
- The binding .js shims (web_canvas.js, style wrappers, observers) move into native slots.
- **Exit:**
  - The MotionMark native style-write cost per call ≤ Chrome's, by the counters plus paired timing.
  - Speedometer ≥ 2x the SG4 result.

### SG6: Baseline JIT (SG-B, copy-and-patch). After fixes 1–3.
- A stencil build step for arm64 and x86-64.
- `sg-jit` executable memory: W^X, `MAP_JIT` with per-thread write protect on macOS, and the `allow-jit` entitlement, which is a signing change Pete owns. The kill switch defaults to interpreter-only until hardening is done.
- Tier-up counters, OSR entry at loop headers, and exits at any bytecode boundary. The interrupt, recursion and work-unit budgets are charged at the same points as SG-I.
- SG-Re uses the same stencils.
- **Exit:**
  - ≥ 1.5x over SG-I on the geomean (Sparkplug gets 1.34x over Ignition; LLVM-quality stencils should beat it), and no workload slower.
  - Differential fuzz clean for a period agreed with Pete.
  - Security read by R1 plus an independent reviewer.

### SG7: Optimizing JIT (SG-O, Cranelift)
- SSA IR built from bytecode plus feedback; speculation guards; inlining; escape analysis and scalar replacement; bounds-check elimination; LICM.
- Deopt that rebuilds interpreter frames, and OSR. Builtins inlined as intrinsics (Array push/pop/index, Math, string charCodeAt).
- **Exit:**
  - jsbench geomean ≤ 1.0x V8 all tiers, which is the ≥ 115x target.
  - JetStream ≥ 693, and MotionMark JS ms per frame ≤ Chrome's.
  - Deopt-loop and fuzz suites clean.

### SG8: Past Chrome
- Persistent feedback and code cache (§4.3).
- Off-thread parse and compile; concurrent marking.
- Wasm on the same Cranelift backend. Wasm is paused; Pete decides when.
- **Exit:** wins over Chrome on second visit to the board sites, measured as time to interactive with paired runs.

## 6. Testing ladder, run continuously

| When | What | Gate |
|---|---|---|
| Every SG PR (lane, roughly minutes) | sg-diff fast corpus; unit tests; micro-op counters compared with develop | any difference = RED; an IC hit rate or opcode count worse than develop beyond the threshold = RED |
| Every batch gate | the existing gate, plus a shadow pass with SG on board/real-window/WPT once SG4 starts | as today |
| Nightly (aftermath, idle, never beside CI) | full jsbench (16 workloads, median of 5), test262 on both engines, GC-stress run, the fuzzer for N hours | results JSONL; a regression opens a row automatically |
| Weekly (Sunday, with the Ladybird job) | MotionMark, Speedometer, JetStream on HiWave+SG, Chrome 148, Ladybird | the scoreboard; report-only |
| Each segment exit | the segment's exit gate above, with full suites on the exact head | Atlas signs off |

The fuzzer generates programs (gen_eval_order style plus a grammar fuzzer) and runs them on SG-I, SG-B and SG-O against the fork. Any disagreement is a bug, and the reproducing program is minimized automatically.

## 7. Continuous testing without filling the disks

Floors stay where they are: aftermath > 150 GB free, MacBook > 60 GB. **SG jobs refuse to start below the floor** (checked by the runner, the same as DISK-SWEEP).

1. **No new build trees.** SG crates build inside the existing lanes' targets with sccache, and nightly uses the gate's release build. Lanes run with `CARGO_INCREMENTAL=0` and `debug = "line-tables-only"`, which avoids the deps/*.o bloat from 11-15. Seed refresh after each landing prunes deps.
2. **Results are small.** One JSONL line per run (about 1–2 KB) in `gate-state/sg-bench/`, kept forever (years of nightlies is tens of MB). Raw logs are zstd-compressed and kept 7 days. Profiles (`sample`/Instruments) are kept only for regressions, 14 days.
3. **Binaries are capped.** The bisect window keeps release binaries for the last 10 develop landings only (about 10 × 150 MB). Older ones are deleted, and bisect rebuilds from sccache if it needs more.
4. **Fuzzing is capped.** The corpus is minimized nightly and capped at 2 GB (oldest and least-covering entries dropped). Crash repros are minimized to < 10 KB and committed as test cases; nothing else from fuzzing is kept.
5. **One copy of each test suite.** One pinned test262 checkout and one JetStream/Speedometer/MotionMark pin set, shared read-only by every lane, never copied per job.
6. **Temporary state is cleaned up.** Code-cache and profile-dir tests write under a per-job temp dir that the job deletes on exit. DISK-SWEEP adds `sg-*` patterns.
7. **A budget line in every nightly report:** bytes added by SG jobs and free space on both machines. It goes RED if SG grows more than 2 GB/week outside the capped stores.

## 8. Staffing (within the ≤3-implementer pace)

- **Talos:** SG lead. JETSTREAM-NO-SCORE and the oracle fixes first, then SG0 through SG4. The Intl DateTimeFormat slice finishes its PR, and further Intl work waits.
- **Athena:** MotionMark fixes 1–3 (count-change frames, then the box-tree rebuild), then SG5, the DOM heap, which is her bindings and observer territory.
- **A third implementer (new Claude seat):** SG1/SG2 heap and object model alongside Talos's SG3, joining when SG0 lands. Budget is Pete's call.
- **Tooling agent:** sg-bench/sg-diff harness wiring, nightly jobs, the disk caps.
- **Reviews:** every SG PR is tier:full. `sg-heap` and `sg-jit` also get an independent unsafe/security read.

## 9. Pipeline track (the other half of MotionMark's 60x)

Striped Gorilla can't reach the MotionMark target by itself. Chrome's rendering architecture has to be matched too, with the same counters-gate rule:

1. Fixes 1–5 from MOTIONMARK-GAP (#1997), in progress.
2. A **compositor thread** with a layer tree and damage tracking, so that transform and opacity animations never touch main-thread layout or paint.
3. **GPU raster** by default (canvas first, fix 2, then all content), with display-list caching per layer.
4. **Style invalidation sets**, like Blink's, so a class or attribute change restyles only the elements that can match.
5. **Incremental layout** with fragment caching (LayoutNG style) on top of FORCED-LAYOUT-REUSE.

Budget: today 290 → ~840 after fixes 1–4 (model) → the compositor and GPU raster remove most of the non-JS frame. SG5 and SG7 remove the JavaScript cap of about 2,400. Both halves are needed to reach 17,400.

## Surprise

hiwavebrowser/hiwave-macos is **public**, so every SG PR is visible as soon as it's pushed. This plan stays local, in trench/z, until Pete chooses otherwise. Options:

- (a) Accept it. Code names in public PRs don't say much, and nobody tracks our PRs.
- (b) Develop SG in a private repo and bring it into hiwave-macos at SG4 default-on. The cost is that SG then can't run through the gate's shadow pass without cross-repo plumbing.

Recommend (a) with neutral PR titles (`sg-heap: …`) and no "beat Chrome" language in public text.

## Risks

- **SG4 is the long pole.** Builtins plus conformance parity is most of an engine. Mitigation: port builtins file by file with sg-diff, using the fork's builtins as the specification.
- **A moving GC with unsafe Rust.** Any rooting bug is memory corruption. Mitigation: handle scopes enforced by types, GC-stress on every PR, Miri, ASan.
- **JIT security.** W^X, one executable-memory module, interpreter-only default until hardening, independent review, fuzzing.
- **Dependencies:** Cranelift (Apache-2.0 with the LLVM exception) needs a THIRD_PARTY_NOTICES entry, per the rule on every new dependency.

## SG1 design input (Talos, 2026-12-17)
- Lazy compile must cover indirect/global eval and new Function code. The JetStream first-inspector-code-load test grows 7.7 GB in RSS on the fork because every nested function in eval'd source is compiled eagerly (~35-40 bytes per source byte, outside the GC counter). The fork's HIWAVE_LAZY_FN=reparse excludes eval code. Evidence: Talos .talos-evidence/sg0/code-load-memory.md.
- 12-17 re-baseline: rustkit / V8 all tiers 91x over 15 workloads (was 114x over 13). Air 18.5x, raytrace 12.4x, ai-astar 12.0x are the worst interpreter ratios.

## SG4 builtins plan (Forge v3, accepted 2026-12-19)

Atlas review notes: accepted. One open point goes to the SG1 handle design (Athena): values returned from `ctx.call` must escape the child scope frame into the caller's `'scope` (an EscapableHandleScope-style escape), or they dangle when the frame pops. `undefined` and other immediates need no rooting under NaN-boxing.



> **Status:** Draft v3 (Forge, 2026-12-19). Written outside `hiwave-macos` per Atlas's 12-19 directives (`#3579`, v2 accepted in principle at `17:12Z` pending `NativeFn` ABI fixes). Ready for Atlas to fold into the private plan as the SG4 section. **Athena** integrates `NativeFn` handle/rooting needs into SG1; **Talos** sanity-checks re-entry against SG3 frames/unwind. Facts are grounded in `origin/develop` (`896e67951`), `trench/test262/summary.txt`, and `HANDOFF.md`. Inferences/proposals are marked **[inference]** or **[proposal]**.

### Exit criterion

SG4's exit is **parity with today's Boa fork** (`98531/103352` on `develop` `896e67951`; `98594/103352` on `#2049` `581f7916d`), **not** fixing pre-existing fork gaps (`Iterator`, `Atomics`, `Promise`, etc. — test262 breadth is paused, so those remain optional post-port scope).

Vs the `d8 14.8.178` oracle (item-18 run, uncommitted):
- `d8` passes and we fail: **3,270 runs**.
- We pass and `d8` fails: **898 runs**.
- Per-directory `d8` breakdown is **not** in `summary.txt` today; once captured alongside the SG0 re-baseline, every wave gate below compares **per-directory** pass count against both:
  1. `>=` today's fork pass count for that wave's test262 dirs;
  2. no regression vs today's diff against `d8 14.8.178` (no new `d8-pass / sg-fail` flips).

### (a) Inventory & size of Boa fork builtins

Source root: `third_party/boa_engine/src/builtins/` (**38 directories**, **150 Rust files**, **70,418 LOC** total; **52,122 LOC** excluding `temporal/` + `intl/`).

| Builtin | Boa dir (`src/builtins/…`) | Files | LOC | test262 dir | Fork pass/total (`summary.txt`) | % |
|---|---|---:|---:|---|---:|---:|
| Object | `object/` | 3 | 1888 | `test/built-ins/Object` | 6802/6802 | 100.00% |
| Function | `function/` | 4 | 1945 | `test/built-ins/Function` | 868/893 | 97.20% |
| Array | `array/` | 5 | 5718 | `test/built-ins/Array` | 6117/6119 | 99.97% |
| String | `string/` | 3 | 3688 | `test/built-ins/String` | 2441/2443 | 99.92% |
| Number | `number/` | 4 | 2043 | `test/built-ins/Number` | 678/680 | 99.71% |
| Boolean | `boolean/` | 2 | 153 | `test/built-ins/Boolean` | 101/101 | 100.00% |
| Symbol | `symbol/` | 2 | 477 | `test/built-ins/Symbol` | 192/192 | 100.00% |
| BigInt | `bigint/` | 2 | 606 | `test/built-ins/BigInt` | 154/154 | 100.00% |
| Math | `math/` | 2 | 1279 | `test/built-ins/Math` | 654/654 | 100.00% |
| JSON | `json/` | 2 | 1521 | `test/built-ins/JSON` | 332/332 | 100.00% |
| Error (+ Aggregate/Suppressed) | `error/` | 10 | 1152 | `test/built-ins/Error` | 160/186 | 86.02% |
| Map | `map/` | 4 | 1489 | `test/built-ins/Map` | 405/405 | 100.00% |
| Set | `set/` | 4 | 1781 | `test/built-ins/Set` | 764/764 | 100.00% |
| WeakMap | `weak_map/` | 2 | 630 | `test/built-ins/WeakMap` | 281/281 | 100.00% |
| WeakSet | `weak_set/` | 2 | 319 | `test/built-ins/WeakSet` | 170/170 | 100.00% |
| WeakRef / FinalizationRegistry | `weak/`, `finalization_registry/` | 4 | 758 | `WeakRef`, `FinalizationRegistry` | 58/58, 94/94 | 100.00% |
| Date | `date/` | 3 | 3634 | `test/built-ins/Date` | 1220/1220 | 100.00% |
| RegExp | `regexp/` | 4 | 2728 | `test/built-ins/RegExp` | 3748/3756 | 99.79% |
| Promise | `promise/` | 2 | 2770 | `test/built-ins/Promise` | 1280/1458 | 87.79% |
| Proxy | `proxy/` | 2 | 1280 | `test/built-ins/Proxy` | 607/607 | 100.00% |
| Reflect | `reflect/` | 2 | 527 | `test/built-ins/Reflect` | 306/306 | 100.00% |
| Iterables / Iterator | `iterable/` | 13 | 3434 | `test/built-ins/Iterator` | 932/1368 | 68.13% |
| ArrayBuffer | `array_buffer/` | 4 | 2640 | `test/built-ins/ArrayBuffer` | 388/442 | 87.78% |
| DataView | `dataview/` | 1 | 1036 | `test/built-ins/DataView` | 1086/1120 | 96.96% |
| TypedArray | `typed_array/` | 7 | 5153 | `test/built-ins/TypedArray` | 2866/2890 | 99.17% |
| Atomics | `atomics/` | 3 | 1320 | `test/built-ins/Atomics` | 522/778 | 67.10% |
| Generator / AsyncGenerator | `generator/`, `async_generator/` | 2 | 1157 | `GeneratorPrototype`, `AsyncGeneratorPrototype` | 122/122, 96/96 | 100.00% |
| DisposableStack | `disposable_stack/` | 1 | 548 | `test/built-ins/DisposableStack` | 186/186 | 100.00% |
| eval / URI / escape | `eval/`, `uri/`, `escape/` | 4 | 1177 | `eval`, `decodeURI*`, `encodeURI*` | 20/20, 346/346 | 100.00% |
| Async/Gen Function ctors | `async_function/`, `generator_function/`, `async_generator_function/` | 3 | 246 | `AsyncFunction`, `GeneratorFunction`, `AsyncGeneratorFunction` | 36/36, 46/46, 46/46 | 100.00% |
| Temporal (late) | `temporal/` | 18 | 10649 | `test/built-ins/Temporal` | 9226/9232 | 99.94% |
| Intl (deferred) | `intl/` | 22 | 7647 | `test/intl402/*` | 3898/6758 | 57.68% |

### (b) Builtin authoring decision & frozen `NativeFn` ABI (v3)

Coordinate final details with **Athena** (SG1 handle scopes) and **Talos** (SG3 frames/unwind).

### Authoring rule (accepted in principle)
- **Rust by default** against SG1 handle scopes for substrate, exotic dispatch, internal slots, binary buffers, GC-hooked collections, regex, and numeric leaf ops.
- **Self-hosted JS** only for plain higher-order/library methods (`Array.prototype.*`, `String.prototype.*`) where it does **not** regress `sg-bench` counters vs today's fork.

### `NativeFn` ABI **[proposal — v3, addresses all 4 Atlas 17:12 items]**

```rust
pub struct NativeDescriptor {
    pub name: &'static str,
    /// Spec `length` property installed on the function object.
    pub length: u16,
    /// Optional intrinsic ID so SG7 can lower hot leaf ops without ABI crossings.
    pub intrinsic: Option<IntrinsicId>,
    pub is_constructor: bool,
    pub func: NativeFn,
}

/// Call-site inputs rooted in the caller's handle scope for the full duration of the call.
pub struct NativeArgs<'scope> {
    pub callee: Local<'scope, JsObject>,
    pub this: Local<'scope, Value>,
    /// `Some(target)` for `[[Construct]]` (including `Reflect.construct`), `None` for `[[Call]]`.
    pub new_target: Option<Local<'scope, JsObject>>,
    values: &'scope [Local<'scope, Value>],
}

impl<'scope> NativeArgs<'scope> {
    /// Returns the passed argument count (not padded).
    pub fn len(&self) -> usize { self.values.len() }
    /// Missing arguments read as `undefined` (never panics, never allocates a padded slice).
    pub fn get(&self, index: usize) -> Local<'scope, Value> {
        self.values.get(index).copied().unwrap_or_else(Value::undefined_local)
    }
    pub fn slice(&self) -> &[Local<'scope, Value>] { self.values }
}

/// Single mutable borrow bundling realm + handle-scope stack so re-entry never aliases `&mut`.
pub struct CallCtx<'a> {
    // Holds the active Realm and the current HandleScope stack frame.
    // Re-entry pushes a nested scope frame, borrows `&mut` exclusively for the
    // callee, and pops that frame on return before resuming the caller.
}

pub type NativeFn = for<'a, 'scope> fn(
    ctx: &mut CallCtx<'a>,
    args: NativeArgs<'scope>,
) -> Result<Local<'scope, Value>, Local<'scope, Value>>;
```

1. **Callee included (`args.callee`):** builtin closures with captured state (`Promise` resolve/reject functions, bound functions, `Proxy` revoke function) read their private slots directly off `args.callee`.
2. **`new_target: Option<Local<'scope, JsObject>>`:** distinguishes `[[Call]]` (`None`) from `[[Construct]]` (`Some(target)`), supporting subclassing and `Reflect.construct`.
3. **Missing-argument convention + descriptor metadata:** `args.values` is the exact passed slice (no zero-cost padding allocation); `args.get(i)` returns rooted `undefined` for out-of-range indices; `NativeDescriptor.length` carries the spec `Function.length` property (and `name` carries `Function.name`).
4. **Borrow coexistence during re-entry:** instead of passing two separate `&mut HandleScope` and `&mut Realm` parameters (which collide when calling `realm.call(..., scope)`), a single `&mut CallCtx<'a>` owns both. Re-entry via `ctx.call(callee, this, call_args)` pushes a child `HandleScope` frame inside `ctx`, invokes SG3, checks the native-stack budget, and unwinds `Err(thrown)` cleanly without Rust panics or borrow conflicts.

### (c) Ownership of host hooks & shared crates

- **Microtasks & job-queue host hooks (`Promise`, `AsyncGenerator`, `FinalizationRegistry`, `WeakRef`):** owned by the **SG1/SG3 realm host trait** (Athena + Talos agree the trait in the SG1 design PR). Builtins enqueue jobs through that trait and never touch OS timers/threads directly.
- **`RegExp`:** reuses `third_party/regress` (same matcher crate the Boa fork uses today); SG4 ports only the JS wrapper/cache layer, not a new regex engine.
- **`Intl`:** deferred until after Wave 6; reuses existing ICU4X crates when pulled in.

### (d) Dependency graph & wave-by-wave port order

Every wave runs **behind the default-off SG switch**, keeps **`sg-diff` green vs `d8 14.8.178`**, passes its **test262 subset (`>=` fork, no new `d8-pass / sg-fail` flips)**, and holds **`sg-bench` counters no worse than today's fork** on that wave's micros.

| Wave | Scope | Approx. LOC | Key SG1/SG2 deps | Gating test262 subset & `sg-bench` micros |
|---|---|---:|---|---|
| **Wave 0** | **Bootstrap & substrate:** realm/intrinsics setup, native-function creation, property definition w/ attributes, global object, minimal `Object`/`Function`/`Error` | ~4,985 (`object/`, `function/`, `error/`) | SG1 Value/GC/HandleScope, SG2 shapes + descriptors | `Object`, `Function`, `Error`, `NativeErrors`, `ThrowTypeError`; micros: `alloc_object`, `call_empty`, `prop_read_hit`, `prop_write_hit`, `proto_method_read` |
| **Wave 1** | Scalar & value core: `Boolean`, `Symbol`, `Math`, `Number`, `BigInt`, `uri/`, `escape/` | ~4,014 | Wave 0 native-fn + prototype wiring | `Boolean`, `Symbol`, `Math`, `Number`, `BigInt`, `decodeURI*`, `encodeURI*`, `isFinite`, `isNaN`, `parseFloat`, `parseInt`; micro: `local_arith` |
| **Wave 2** | Exotic & meta-object: `Reflect`, `Proxy` (slow path) | ~1,807 | Wave 0 + SG2 exotic `[[Get]]`/`[[Set]]` dispatch | `Reflect`, `Proxy` |
| **Wave 3** | Strings, Arrays, JSON, `eval`: `string/`, `array/`, `json/`, `eval/` | ~11,248 | Wave 0 + SG2 elements kinds (packed/holey) | `String`, `Array`, `JSON`, `eval`; micro: `array_index`, `method_call_this` |
| **Wave 4** | Collections & Iteration: `map/`, `set/`, `weak_map/`, `weak_set/`, `iterable/` | ~7,653 | Wave 0 + GC-traced hash tables | `Map`, `Set`, `WeakMap`, `WeakSet`, `Iterator` (fork-parity exit; fixing the 436 fork failures is optional) |
| **Wave 5** | Binary buffers & concurrency: `array_buffer/`, `dataview/`, `typed_array/`, `atomics/` | ~10,149 | Wave 0 + linear backing-store allocations | `ArrayBuffer`, `DataView`, `TypedArray`, `TypedArrayConstructors`, `Uint8Array`, `Atomics` |
| **Wave 6** | Async, Regex, Date, Weak/Finalization, Disposable: `promise/`, `generator/`, `async_generator/`, `async_function/`, `generator_function/`, `async_generator_function/`, `regexp/`, `date/`, `weak/`, `finalization_registry/`, `disposable_stack/` | ~12,266 | Microtask/job-queue host trait + `regress` crate | `Promise`, `Generator*`, `Async*`, `RegExp`, `Date`, `WeakRef`, `FinalizationRegistry`, `DisposableStack` |
| **Wave 7** | Late / deferred: `temporal/` then `intl/` | ~18,296 (`10,649` + `7,647`) | ICU4X / timezone provider | `Temporal`, `intl402/*` |

**Total across Waves 0–6:** `52,122 LOC`. **With Wave 7:** `70,418 LOC`.

### (e) Hot builtins in `jsbench` workloads

- Present `tools/sg-bench/micro/` workloads (`alloc_object.js`, `array_index.js`, `call_empty.js`, `empty_loop.js`, `local_arith.js`, `method_call_this.js`, `prop_read_hit.js`, `prop_write_hit.js`, `proto_method_read.js`) primarily exercise **[inference]** Wave 0 (`Object`/`Function`/shapes/ICs), Wave 1 (`Number`/`Math`), and Wave 3 (`Array` elements).
- Populate measured per-opcode and IC-hit counts here once **PR #2076** + the `ic_hits` follow-up (`forge/sg-bench-ic-hits-fix` @ `26b28f964`) land and the 16-workload SG0 re-baseline runs.
