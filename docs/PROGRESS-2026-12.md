# HiWave progress, December 2026

Status as of 2026-12-29. This page covers the macOS reference tree
([hiwave-macos](https://github.com/hiwavebrowser/hiwave-macos)), where RustKit
and Striped Gorilla engine work lands first before syncing to Windows and Linux.
Where a number is compared with Chrome, the reference is pinned Chrome for
Testing 148.0.7778.216 on Apple Silicon.

Every figure below names its source: the
[hiwave-macos releases](https://github.com/hiwavebrowser/hiwave-macos/releases),
its [merged pull requests](https://github.com/hiwavebrowser/hiwave-macos/pulls?q=is%3Apr+is%3Amerged),
and the measured commits recorded in `hiwave-macos`.

## Releases

| Release | Published (UTC) | Highlights |
|---------|-----------------|------------|
| [V1.8.0](https://github.com/hiwavebrowser/hiwave-macos/releases/tag/V1.8.0) | 2026-12-29 | Striped Gorilla JS engine replacing Boa; same-origin iframes & WebAssembly enabled by default in macOS app; 6-phase networking/loading/GPU/pacing/media performance overhaul |
| [V1.7.1](https://github.com/hiwavebrowser/hiwave-macos/releases/tag/V1.7.1) | 2026-12-25 | Multi-pass GPU submission fix (#2335) and `HiWave/1.7.1` network identity |
| [V1.7.0](https://github.com/hiwavebrowser/hiwave-macos/releases/tag/V1.7.0) | 2026-12-12 | Layout tree reuse (`census2x` ~12.7 → ~17.7), off-screen paint culling & baked gradients, Yahoo scroll missed frames ~30 → ~8 per 100 |
| [V1.6.0](https://github.com/hiwavebrowser/hiwave-macos/releases/tag/V1.6.0) | 2026-11-21 | First 3-platform RustKit release (macOS, Linux, Windows); AGPL-3.0-or-later relicense |

On sibling platforms, [hiwave-windows](https://github.com/hiwavebrowser/hiwave-windows/releases)
is at **V1.6.1** (2026-12-25) and [hiwave-linux](https://github.com/hiwavebrowser/hiwave-linux/releases)
is at **V1.6.0** (2026-11-21).

## Major milestones in V1.8.0

### 1. Striped Gorilla JS engine

HiWave migrated JavaScript execution off the vendored Boa runtime (`boa_engine`,
`boa_gc`, and `boa_string` removed in `#2589`, `#2592`, `#2593`; `boa_parser` /
`boa_ast` / `boa_interner` remain as parser/AST crates) onto its own bytecode
VM, **Striped Gorilla** (`crates/sg-*` + `hiwave-math`).

- **test262 (`2e58f87`, all files, sloppy + strict runs):** `99,988 / 103,352`
  runs pass (`96.75%`) in `trench/test262/summary.txt`, and `100,022 / 103,352`
  (`96.78%`) in `trench/test262/expectations.txt` (`d287fd391`, 2026-12-25) —
  up from `96,520` (`93.39%`) at V1.6.0 and `97,538` at V1.7.1.
- **Built-in highlights in `summary.txt`:** `Temporal` `9,226 / 9,232`
  (`99.94%`), `Array` `6,119 / 6,119` (`100%`), `Object` `6,802 / 6,802`
  (`100%`), `String` `2,443 / 2,443` (`100%`), `RegExp` `3,748 / 3,756`
  (`99.79%`), `Math` `654 / 654` (`100%`, original `Math.sin`/`Math.cos` in
  `#2607`), `Date`, `Map`, `Set`, `Proxy`, `JSON`, `BigInt`, `SharedArrayBuffer`
  at `100%`, plus `Intl` (`sg-intl`).

### 2. Six-phase performance, loading-order, and memory overhaul

Landed across `#2616`–`#2622` on `develop` (`9ca9415ab` / `55deb41a1`) and
measured directly against pre-perf `develop` (`d3543f333`) on Apple Silicon:

- **Networking & Shield (`#2618`):** persistent HTTP/2 multiplexed (`64` streams
  per host) + HTTP/1.1 keep-alive `ConnectionPool`, singleflight TTL DNS cache,
  RFC 9111 `Vary`-aware + origin-partitioned + 304 revalidating shared HTTP
  cache, site-partitioned 180-per-site cookie jar (`#2604`), lock-free parallel
  `OnceLock<Arc<AdBlocker>>`, shared `document-net` runtime, and zero-base64
  script fetch delivery.
- **Loading order (`#2619`, `#2622`):** non-blocking non-matching `media` CSS,
  demand-filtered async `@font-face`, `<img loading="lazy">` with 1,250 px
  viewport margin, `<link rel="preconnect">`, non-blocking live subresource
  settling, frame-coalesced image relayouts, parallel same-origin iframe
  fetches, and off-thread `spawn_blocking` parsing for stylesheets `>= 16 KiB`.
- **GPU, memory, and thread pools (`#2616`, `#2617`, `#2620`, `#2622`):**
  shared process-wide Metal GPU device, pooled per-frame `DrawArena`
  vertex/index buffers, 256 MiB VRAM LRU `TextureCache`, true LRU decoded image
  cache with same-site VRAM sweep, reusable CoreGraphics glyph scratch contexts
  + partial-LRU font table, process-wide shared 2–6 thread CPU `DecodePool`
  with fair-share per-pool backpressure, LRU live-tab cap (`DEFAULT_MAX_LIVE_TABS = 8`),
  and dropped the unread `nav_event_rx` unbounded channel leak.
- **Frame pacing & UI smoothness (`#2621`):** end-of-turn deferred paint
  coalescing, 2 s idle content-thread parking (40× fewer idle wakes with
  instant `cmd_wake`), `NSScreen.maximumFramesPerSecond` ProMotion helper,
  removed 60 Hz `chrome.html` loading blur-shadow repaints, `RustKitView`
  dirty-present skip, and coalesced live window resizes.
- **Media pipeline (`#2598`, `#2602`, `#2617`, `#2620`, `#2622`):** shadow-DOM
  media discovery, monotonic B-frame GOP decode, HEVC/H.264 VideoToolbox,
  zero-copy `mseAppend`, zero-swizzle native BGRA video upload (`Bgra8Unorm`),
  AVF in-flight dedup + 1-chunk prefetch, adaptive AVF polling, and tightened
  MSE audio start wait.

#### Measured load-time & real-site A/B results (`d3543f333` → `9ca9415ab`)

| Benchmark | Pre-perf `develop` (`d3543f333`) | V1.8.0 (`9ca9415ab`) | Delta |
|---|---:|---:|---:|
| Synthetic `heavy_subresources` (median) | 912.8 ms (90 TCP / 90 reqs) | **434.6 ms** (13 TCP / 55 reqs) | **-52.4% (2.10× faster)** |
| Synthetic `shield_burst` | 1,040.5 ms (89 TCP) | **361.7–551.1 ms** (11–13 TCP) | **-47.0% to -65.2%** |
| Synthetic `heavy_interaction` (median / best) | 770.8 ms | **712.4 ms / 678.7 ms** | **-7.6% / -12.0%** |
| Live Top-20 A/B (`tools/site_ab/ab.py`): `wikipedia` | 6,220 ms | **4,453 ms** | **-28.4%** (0.00% diff on matching state) |
| Live Top-20 A/B: `x` | 2,866 ms | **2,091 ms** | **-27.1%** (0.00% pixel diff) |
| Live Top-20 A/B: `weather` | 3,135 ms | **2,320 ms** | **-26.0%** (0.00% pixel diff) |
| Live Top-20 A/B: `apple` | 6,957 ms | **5,273 ms** | **-24.2%** (0.00% pixel diff) |
| Live Top-20 A/B: `shopify` | 10,077 ms | **7,872 ms** | **-21.9%** (0.00–0.17% diff) |
| Live Top-20 A/B: `instagram` | 9,111 ms | **7,648 ms** | **-16.1%** (0.00% diff on matching state) |
| Live Top-20 A/B: `facebook` | 6,406 ms | **5,472 ms** | **-14.6%** (0.17–0.21% diff) |
| Live Top-20 A/B: `google` | 2,455 ms | **2,160 ms** | **-12.0%** (0.06–0.08% diff) |
| Live Top-20 A/B: `netflix` | 11,513 ms | **10,527 ms** | **-8.6%** (0.00% pixel diff) |
| Live Top-20 A/B: `linkedin` | 6,496 ms | **6,184 ms** | **-4.8%** (0.00% pixel diff) |
| Live Top-20 A/B: `reddit` | 464 ms | **449 ms** | **-3.2%** (0.00% pixel diff) |

### 3. Test inventory growth (`develop` `55deb41a1`, 2026-12-29)

- `rustkit-engine` headless lib: **4,276** tests (up from 2,588 on 2026-11-16 and 3,740 on 2026-12-16)
- `rustkit-engine` default lib: **1,277** tests (up from 1,128)
- `rustkit-layout`: **1,106** tests (up from 978 on 2026-11-16 and 1,054 on 2026-12-16)
- `rustkit-bindings`: **1,095** tests (up from 732 on 2026-11-16 and 973 on 2026-12-16)
- `hiwave-app`: **441** tests
- `rustkit-renderer`: **290** tests
- `rustkit-net`: **242** tests (up from 140)
- `rustkit-http`: **183** tests
- `rustkit-js` + `sg-*` lib (`sg-vm`, `sg-builtins`, `sg-bytecode`): **176** tests
- `parity-capture`: **115** tests
- `rustkit-media`: **72** lib + **9** AVFoundation integration tests
- `rustkit-image`: **36** tests
- Python script guards (`scripts/tests/`): **1,995** `test_*` functions across **135** files (up from 1,103)

## Known issues & work in progress

- **Video playback:** AVFoundation/VideoToolbox and MediaSource Extensions playback stability and playback speed across live sites are still actively being worked on.
- **Page-loading edge cases:** a few remaining page-loading and script-settle edge cases on complex live sites are still being resolved.
- **Compute benchmarks & JIT:** Striped Gorilla and `wasmi` run interpreted (no JIT yet); Speedometer, MotionMark, JetStream, Census2x, and WPT have not yet been re-measured on V1.8.0.
- **Platform sync:** Windows (`V1.6.1`) and Linux (`V1.6.0`) have not yet been synced to the V1.8.0 macOS engine tree.
