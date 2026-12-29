<p align="center">
  <img src="https://raw.githubusercontent.com/hiwavebrowser/hiwave-windows/master/docs/logo.png" alt="HiWave" width="140" />
</p>

<h1 align="center">HiWave</h1>

<p align="center">
  <strong>Focus. Flow. Freedom.</strong><br>
  A privacy-first browser built from scratch in Rust — designed to help you browse less, not more.
</p>

<p align="center">
  <a href="#platform-status">Status</a> •
  <a href="#recent-progress">Progress</a> •
  <a href="#hiwave-devtools-mcp--antigravity-plugin">DevTools &amp; MCP</a> •
  <a href="#what-is-hiwave">What is HiWave?</a> •
  <a href="#downloads">Downloads</a> •
  <a href="#platforms">Platforms</a> •
  <a href="#quick-start">Quick Start</a> •
  <a href="#contributing">Contributing</a> •
  <a href="#support-the-project">Support</a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/engine-RustKit_(original)-orange" alt="Engine: RustKit" />
  <img src="https://img.shields.io/badge/status-alpha-blueviolet" alt="Status: Alpha" />
  <img src="https://img.shields.io/badge/license-AGPL--3.0--or--later-blue" alt="License: AGPL-3.0-or-later" />
</p>

<p align="center">
  <a href="https://github.com/hiwavebrowser/hiwave/actions/workflows/parity-unified.yml">
    <img src="https://github.com/hiwavebrowser/hiwave/actions/workflows/parity-unified.yml/badge.svg" alt="Parity Tests" />
  </a>
</p>

<p align="center">
  <img src="badges/parity-overall.svg" alt="Overall Parity" />
  <img src="badges/perf-score.svg" alt="Performance" />
</p>

---

## Platform Status

| Platform | Build | Parity | Tests | Performance |
|----------|-------|--------|-------|-------------|
| macOS | ![Build](badges/build-macos.svg) | ![Parity](badges/parity-macos.svg) | ![Tests](badges/tests-macos.svg) | ![Perf](badges/perf-macos.svg) |
| Windows | ![Build](badges/build-windows.svg) | ![Parity](badges/parity-windows.svg) | ![Tests](badges/tests-windows.svg) | ![Perf](badges/perf-windows.svg) |
| Linux | ![Build](badges/build-linux.svg) | ![Parity](badges/parity-linux.svg) | ![Tests](badges/tests-linux.svg) | ![Perf](badges/perf-linux.svg) |

**Reading this table honestly:** the three platforms measure different things
today. macOS numbers are visual-parity cases (pixel comparison against Chrome);
Windows and Linux numbers are `cargo test` results from each platform's CI. A
"no data" parity badge means parity has genuinely never been captured on that
platform — it is not inferred from anything else, and a passing build is never
evidence of pixel fidelity. Details in
[How these numbers are produced](#how-these-numbers-are-produced).

The macOS parity badge reads from a metrics feed that has not been refreshed,
so it shows a stale figure. The measured macOS numbers are the ones below.

### V1.8.0 on macOS (2026-12-29)

macOS is the reference tree where RustKit and Striped Gorilla engine work lands first (`hiwave-macos` **V1.8.0**). Windows (**V1.6.1**, 2026-12-25) and Linux (**V1.6.0**, 2026-11-21) have not yet been synced to the V1.8.0 engine tree.

| | macOS | Windows | Linux |
|---|---|---|---|
| Latest release | [V1.8.0](https://github.com/hiwavebrowser/hiwave-macos/releases/tag/V1.8.0) (2026-12-29) | [V1.6.1 (Windows)](https://github.com/hiwavebrowser/hiwave-windows/releases/tag/V1.6.1) (2026-12-25) | [V1.6.0 (Linux)](https://github.com/hiwavebrowser/hiwave-linux/releases/tag/V1.6.0) (2026-11-21) |
| JavaScript engine | Striped Gorilla (`crates/sg-*`) | Boa (pre-1.8 sync) | Boa (pre-1.8 sync) |
| Browser-interface board vs Chrome 148 | 42 / 42 (2026-12-16 gate; not yet re-run on V1.8.0) | 17 / 42 (at V1.6.0) | 38 / 42 (at V1.6.0) |
| Test suite (measured at release) | 4,276 headless engine lib; 1,277 default engine lib; 1,106 layout; 1,095 bindings; 441 app; 290 renderer; 242 net; 183 http; 176 js+sg; 115 parity-capture; 72+9 media; 36 image; 1,995 Python guards (`55deb41a1`) | CI green, 162 native shell tests (at V1.6.0) | 6,528 passing, 33 known failures (at V1.6.0) |

macOS V1.8.0 also measures:
- **test262 (`2e58f87`, Striped Gorilla + Intl):** 99,988 / 103,352 runs pass (96.75%) in `summary.txt` (100,022 / 103,352 = 96.78% in `expectations.txt`, `Temporal` 99.94%; up from 96,520 at V1.6.0 and 97,538 at V1.7.1).
- **Load-time overhaul vs pre-perf `develop` (`d3543f333` → `9ca9415ab`):** synthetic `heavy_subresources` 912.8 ms → **434.6 ms** (-52.4% / 2.10× faster, 90 → 13 TCP connections); `shield_burst` 1,040.5 ms → **361.7–551.1 ms** (-47% to -65%).
- **Live Top-20 real-site A/B (`tools/site_ab/ab.py` vs `d3543f333`):** **-12% to -28% faster** across Google, Facebook, Instagram, Shopify, Apple, Weather, X, and Wikipedia (-3% to -9% on Reddit, LinkedIn, Netflix) at 0.00%–0.21% cross-arm pixel diff.

New in V1.8.0 (macOS):
- **Striped Gorilla JS engine** replaces the vendored Boa runtime (`boa_engine`/`boa_gc`/`boa_string` removed).
- **Same-origin `<iframe>` documents and WebAssembly (`wasmi`)** enabled by default in the macOS app, alongside IndexedDB 3.0, AVIF image decoding, and Chrome 148 style parity.
- **Six-phase performance overhaul:** persistent HTTP/2 + HTTP/1.1 keep-alive connection pooling, RFC 9111 `Vary`/304 shared HTTP cache, lock-free parallel Shield, non-blocking media CSS / demand-filtered async fonts / `<img loading="lazy">` / `<link rel="preconnect">`, shared Metal GPU device, pooled `DrawArena` GPU buffers, 256 MiB VRAM LRU texture cache, shared 2–6 thread CPU image decode pool, end-of-turn deferred paint coalescing, 2 s idle content-thread parking, zero-swizzle BGRA video upload, and LRU live-tab memory cap.

Known gaps / work in progress:
- **Still working on video playback** (AVFoundation/VideoToolbox and MediaSource Extensions stability and playback speed across live sites) **and a few remaining page-loading issues** on complex sites.
- No JIT yet (Striped Gorilla and `wasmi` run interpreted); Speedometer, MotionMark, JetStream, Census2x, and WPT have not yet been re-measured on V1.8.0.
- Cross-origin iframes and on-disk cookie persistence are not enabled yet.
- Windows and Linux have not yet been synced to V1.8.0.

**Per-platform engine status** (what actually renders, what is parsed-but-inert,
known gaps): see each platform README —
[Windows](https://github.com/hiwavebrowser/hiwave-windows#readme) · [macOS](https://github.com/hiwavebrowser/hiwave-macos#readme) ·
[Linux](https://github.com/hiwavebrowser/hiwave-linux#readme).

## Recent progress

Status as of 2026-12-29, macOS tree. Full details and sources for every number:
[docs/PROGRESS-2026-12.md](docs/PROGRESS-2026-12.md) (earlier November report:
[docs/PROGRESS-2026-11.md](docs/PROGRESS-2026-11.md)).

- **Releases:** **V1.8.0** on macOS (2026-12-29), following V1.7.1 (12-25), V1.7.0 (12-12), V1.6.0 across all three platforms (11-21; Windows V1.6.1 on 12-25), V1.5.0 (11-14), V1.4.0 (10-24), V1.3.0 (10-12), V1.2.0 (10-02), and V1.1.0 (09-24).
- **Striped Gorilla JS engine:** replaced Boa runtime in `hiwave-macos` (`#2589`, `#2592`, `#2593`), raising test262 pass rate to **96.75%** (`99,988 / 103,352` in `summary.txt`; `96.78%` in `expectations.txt`, including `Temporal` at 99.94% and `Intl`).
- **Six-phase loading, threading & GPU overhaul (`#2616`–`#2622`):** cut synthetic subresource load time by **-52.4%** (912.8 → 434.6 ms; 90 → 13 TCP connections), shield-burst load time by **-47% to -65%**, and live Top-20 real-site load times by **-12% to -28%** across Google, Facebook, Instagram, Shopify, Apple, Weather, X, and Wikipedia with 0.00%–0.21% pixel diff.
- **Tests:** headless `rustkit-engine` lib tests grew from 1,496 (2026-11-02) → 2,588 (11-16) → 3,740 (12-16) → **4,276** (12-29); `rustkit-layout` to **1,106**; `rustkit-bindings` to **1,095**; `rustkit-net` to **242**; Python script guards to **1,995** across 135 files.
- **Now enabled by default (macOS app):** same-origin `<iframe>` documents (`nested_contexts`) and WebAssembly (`wasmi`) (`#2613`), plus AVIF image decoding and IndexedDB 3.0.
- **Work in progress:** video playback (AVFoundation/VideoToolbox + MSE stability and speed across live sites) and a few remaining page-loading edge cases are actively being worked on; a JIT has not shipped yet.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="charts/commit-history-dark.svg">
  <img src="charts/commit-history.svg" alt="Weekly non-merge commits and merged pull requests on hiwave-macos, hiwave-windows and hiwave-linux from 29 December 2025 to 16 November 2026, with cumulative commits. The weeks starting 2 and 9 November have 665 and 928 commits and 171 and 219 merged pull requests." />
</picture>

The chart counts non-merge commits reachable from each platform repo's
`develop` branch, by author date, and merged pull requests by merge date, in
Monday-start weeks (UTC). Merge commits and this umbrella repo's automated
commits are not counted. The last bar is an unfinished week. Data fetched
2026-11-16: [`metrics/commit_history.json`](metrics/commit_history.json),
drawn by [`scripts/commit_history_chart.py`](scripts/commit_history_chart.py).

<details>
<summary>Parity Trend (click to expand)</summary>

![Parity Trend](charts/parity-trend.svg)

</details>

<details>
<summary>Performance Trend</summary>

![Performance Trend](charts/perf-trend.svg)

</details>

<details>
<summary>Platform Comparison</summary>

![Platform Comparison](charts/platform-comparison.svg)

</details>

<details>
<summary>Code Churn Analysis</summary>

View the interactive [**Churn Report Dashboard**](churn-reports/dashboard.html) to see:
- File modification frequency across all platforms
- Line range hotspots indicating areas of active development
- Cross-platform file synchronization patterns
- Divergent development patterns

*Updated weekly via GitHub Actions*

</details>

---

## Visual Parity Testing

RustKit is tested against pinned Chrome for Testing baselines (148 on macOS) using **triple verification**:

| Verification | Description | Weight |
|--------------|-------------|--------|
| **Pixel Diff** | Direct pixel comparison | Primary |
| **Layout Rects** | Element positioning accuracy | Secondary |
| **Computed Styles** | CSS property matching | Diagnostic |

### Platform Support

| Platform | Parity capture | Build + unit tests |
|----------|----------------|--------------------|
| macOS | Active — full headless parity testing | Not yet published to the metrics feed |
| Windows | Pending — awaiting headless rendering port | Published from CI (`metrics-history` branch) |
| Linux | Pending — awaiting headless rendering port | Published from CI (`metrics-history` branch) |

Windows and Linux run hundreds of `cargo test` engine tests in CI on every
master merge; those are real and drive the Build/Tests badges above. What they
do **not** yet have is pixel capture, so their parity badges stay "no data"
rather than borrowing a number from anywhere else.

### Test Cases (26 total)

| Category | Count | Cases |
|----------|-------|-------|
| Built-ins | 5 | `new_tab`, `about`, `settings`, `chrome_rustkit`, `shelf` |
| Websuite | 8 | `article-typography`, `card-grid`, `css-selectors`, `flex-positioning`, `form-elements`, `gradient-backgrounds`, `image-gallery`, `sticky-scroll` |
| Micro-tests | 13 | `backgrounds`, `bg-pure`, `bg-solid`, `combinators`, `form-controls`, `gpu-gradient-regression`, `gradient-no-radius`, `gradient-radius-only`, `gradients`, `images-intrinsic`, `pseudo-classes`, `rounded-corners`, `specificity` |

The case list above is taken from the harness's own results file, not
maintained by hand — if it drifts from `parity_test_results.json`, the results
file wins.

### Running Parity Tests

```bash
# Run all tests with 3 iterations (macOS - fully supported)
cd hiwave-macos
python3 scripts/parity_swarm.py --scope all --iterations 3

# Windows/Linux parity tests require parity-capture binary
# which is currently only available on macOS.
# Scripts exist but will fail until headless support is ported.

# Run with Xvfb (Linux - once headless support is ported)
cd hiwave-linux
xvfb-run python3 scripts/parity_swarm.py --scope all
```

*The scheduled [parity workflow](https://github.com/hiwavebrowser/hiwave/actions/workflows/parity-unified.yml) last completed on 2026-11-05; its runs since then were cancelled. Current macOS figures come from the batch gate described in [Recent progress](#recent-progress).*

---

## HiWave DevTools (MCP & Antigravity Plugin)

[`hiwave-devtools/`](hiwave-devtools/) provides an **Antigravity plugin** and a **universal stdio MCP server** for driving HiWave (RustKit + Striped Gorilla JS) and comparing visual rendering against pinned Chrome 148 **without excessive screenshots**.

Instead of repeatedly capturing and visually diffing full-page screenshots, agents call `hiwave_compare_chrome` to run HiWave and Chrome in parallel and receive structured stage-by-stage attribution (`DOM -> STYLE -> GEOMETRY -> PAINT`), the `first_innermost` divergence root, exact computed-style and box deltas (`dx`/`dy`/`dw`/`dh`), Striped Gorilla JS console/exception telemetry, and RustKit CSS cascade provenance (winning rule + overridden declarations). Opt-in PNG screenshots, crops, pixel-diff percentages, and red/blue box overlays remain available via `hiwave_screenshot` when paint/rasterization itself needs visual inspection.

### Install

```bash
# 1. Build HiWave's headless binaries in hiwave-macos
cd hiwave-macos
cargo build -p parity-capture -p hiwave-mcp
(cd tools/parity_oracle && npm ci)

# 2. Install as an Antigravity plugin (~/.gemini/config/plugins/hiwave-devtools)
cd ../hiwave-devtools
./scripts/install-antigravity-plugin.sh ../hiwave-macos

# 3. Or print ready-to-use MCP configs for other LLM suites
#    (Claude Code, Claude Desktop, Cursor, Codex CLI, Gemini CLI, VS Code)
./scripts/install-mcp.sh
```

See [`hiwave-devtools/README.md`](hiwave-devtools/README.md) for the full 14-tool reference, client templates, and self-test suite.

---

## How these numbers are produced

Every number on this page has a path back to a machine that measured it. If a
number has no such path, it does not get published — "no data" is a valid and
honest state.

| Number | Producer | Where it lives | Consumer |
|--------|----------|----------------|----------|
| macOS parity % | Headless pixel capture vs Chrome baselines (`parity_swarm.py`) | `hiwave-macos` parity artefacts | [`collect_metrics.py`](scripts/collect_metrics.py) |
| Windows build + tests | Windows CI on master merges | [`hiwave-windows@metrics-history`](https://github.com/hiwavebrowser/hiwave-windows/tree/metrics-history) (`metrics/history.csv`, append-only) | same |
| Linux build + tests | Linux CI on master merges | [`hiwave-linux@metrics-history`](https://github.com/hiwavebrowser/hiwave-linux/tree/metrics-history) (`metrics/history.csv`, append-only) | same |
| Badges | [`generate_badges.py`](scripts/generate_badges.py) from `metrics/unified.json` | [`badges/`](badges/) | this README |

The aggregation runs in [`metrics.yml`](.github/workflows/metrics.yml) (daily,
and on dispatch from the platform repos). Rules the pipeline enforces rather
than trusts anyone to remember:

- **Numbers fail closed.** If a feed is unreachable, the platform publishes
  NOT-MEASURED. Nothing is hand-filled, estimated, or carried forward as if
  fresh.
- **Only `master` rows drive public numbers.** A newer measurement from a PR
  branch never wins.
- **Build status is read, never inferred.** A parity number existing is not
  evidence the build passes, and vice versa.
- **Measurements carry their own commit and timestamp.** A number older than
  its badge admits it (`… · Nd stale`) instead of posing as current.
- **Different test ontologies never share a denominator.** macOS parity cases
  and Windows/Linux cargo tests are counted separately, and the overall badge
  names its source when both exist.

---

## What is HiWave?

**HiWave** is a new kind of browser — one that respects your attention and privacy.

While most browsers are designed to keep you scrolling endlessly, HiWave actively helps you:
- 🧹 **Close tabs** with The Shelf — park tabs that fade with age
- 🛡️ **Block trackers** at the engine level — no extensions needed
- 🗃️ **Separate contexts** with Workspaces — work stays work, personal stays personal
- ⌨️ **Navigate fast** with keyboard-first design

### Built Different

Unlike Chrome, Firefox, or Safari, **HiWave runs on RustKit** — our own browser engine written in Rust. HTML, CSS, layout, painting, web APIs, and (on macOS V1.8.0+) the **Striped Gorilla** JavaScript VM are the project's own Rust code.

⚠️ **RustKit Development Status**: RustKit is actively under development and may contain rendering bugs and visual inconsistencies. For the most stable experience, use the WebView/WebKit variants which rely on system rendering engines. RustKit variants are recommended for testing and development purposes.

---

## Downloads

Pre-built binaries are available for all platforms with multiple rendering backend options:

### 📦 [Latest Weekly Build](https://github.com/hiwavebrowser/hiwave/releases/latest) (built every Monday from the pinned platform commits)
### 📦 [Nightly Build](https://github.com/hiwavebrowser/hiwave/releases/tag/nightly) (last built 2026-07-10; the nightly workflow is failing)

Platform releases with full notes are published in each platform repo: [macOS](https://github.com/hiwavebrowser/hiwave-macos/releases), [Linux](https://github.com/hiwavebrowser/hiwave-linux/releases), [Windows](https://github.com/hiwavebrowser/hiwave-windows/releases).

### Build Variants

Each platform offers multiple build variants with different rendering backends:

#### 🪟 Windows
- **`hiwave-windows-rustkit`** — RustKit hybrid mode (RustKit for content, WebView2 for UI) ⚠️ *In Development*
- **`hiwave-windows-webview2`** — WebView2 fallback (uses Edge Chromium for all rendering) ✅ *Stable*
- **`hiwave-windows-native-win32`** — 100% RustKit native Win32 (experimental) 🚧 *Experimental*

#### 🍎 macOS
- **`hiwave-macos-rustkit`** — RustKit renders every page ⚠️ *In Development*. For the state of the browser's own interface, see the [hiwave-macos README](https://github.com/hiwavebrowser/hiwave-macos#readme). The WebKit-for-content fallback was removed in October 2026: on macOS, pages always render in RustKit.

#### 🐧 Linux
- **`hiwave-linux-webview`** — GTK WebKit2 (uses system WebKit for all rendering) ✅ *Stable*
- **`hiwave-linux-rustkit`** — RustKit hybrid mode (experimental) 🚧 *Experimental*
- **`hiwave-linux-native-linux`** — 100% RustKit native (experimental) 🚧 *Experimental*

**Recommendation**: On Windows and Linux, choose the **WebView2/WebKit variants** for daily use. On macOS, RustKit is the only content engine; treat it as alpha. RustKit variants are for testing and development as the engine continues to mature.

### Installation & Usage Instructions

#### 🪟 Windows

1. **Download** the desired `.zip` file from the releases page
2. **Extract** the zip file to a location of your choice (e.g., `C:\Program Files\HiWave\`)
3. **Run** `hiwave.exe`

**Security Warning (First Launch):**
- Windows will likely show a "Windows protected your PC" SmartScreen warning because the binary is not signed with a code signing certificate
- Click **"More info"** → **"Run anyway"** to proceed
- This warning appears only on first launch

**Alternative:** Right-click `hiwave.exe` → **Properties** → **Unblock** checkbox → **Apply** → **OK** (before first run)

**Note:** The `webview2` variant requires Microsoft Edge WebView2 Runtime. Windows 11 includes this by default. For Windows 10, it will be installed automatically on first run if missing.

#### 🍎 macOS

1. **Download** the desired `.zip` file from the releases page
2. **Extract** the zip file (double-click in Finder)
3. **Move** `hiwave.app` (if applicable) to your Applications folder, or run the binary directly

**Security Warning (Required for Unsigned Apps):**
- macOS Gatekeeper will block unsigned applications
- When you first try to open HiWave, you'll see **"HiWave cannot be opened because it is from an unidentified developer"**

**To allow HiWave to run:**

**Option 1 (Recommended):**
1. Open **System Settings** → **Privacy & Security**
2. Scroll down to the **Security** section
3. You should see a message about HiWave being blocked with an **"Open Anyway"** button
4. Click **"Open Anyway"** and confirm with your password

**Option 2 (Command Line):**
```bash
# Remove quarantine attribute
xattr -dr com.apple.quarantine /path/to/hiwave

# Or for the app bundle
xattr -dr com.apple.quarantine /Applications/HiWave.app
```

**Option 3 (Control-Click):**
1. Hold **Control** and click the HiWave application
2. Select **"Open"** from the context menu
3. Click **"Open"** in the confirmation dialog

⚠️ **Note:** These security warnings appear because HiWave is not currently code-signed with an Apple Developer certificate. This is standard for open-source projects distributed as pre-built binaries.

#### 🐧 Linux

1. **Download** the desired `.zip` file from the releases page
2. **Extract** the zip file:
   ```bash
   unzip hiwave-linux-*.zip
   ```
3. **Make executable** (if needed):
   ```bash
   chmod +x hiwave
   ```
4. **Run**:
   ```bash
   ./hiwave
   ```

**Dependencies:**
- The `webview` variant requires GTK 3, WebKit2GTK 4.1, and related libraries
- Install on Ubuntu/Debian:
  ```bash
  sudo apt-get install libgtk-3-0 libwebkit2gtk-4.1-0 libayatana-appindicator3-1
  ```
- Install on Fedora:
  ```bash
  sudo dnf install gtk3 webkit2gtk4.1
  ```
- Install on Arch:
  ```bash
  sudo pacman -S gtk3 webkit2gtk
  ```

**AppImage (Coming Soon):** We plan to provide AppImage builds that bundle all dependencies for easier distribution.

---

## Platforms

This repository is the umbrella project containing all HiWave components:

| Platform | Repository | Status |
|----------|------------|--------|
| 🪟 **Windows** | [hiwave-windows](https://github.com/hiwavebrowser/hiwave-windows) | Alpha — RustKit engine, synced from macOS. **V1.6.1** released 2026-12-25 |
| 🍎 **macOS** | [hiwave-macos](https://github.com/hiwavebrowser/hiwave-macos) | Alpha — RustKit + Striped Gorilla JS; the reference platform. **V1.8.0** released 2026-12-29 |
| 🐧 **Linux** | [hiwave-linux](https://github.com/hiwavebrowser/hiwave-linux) | Alpha — RustKit engine, synced from macOS. **V1.6.0** released 2026-11-21 |

Each platform is a git submodule pinned to that repo's `master`; each repo has its own README with platform-specific build instructions.

---

## Quick Start

### Option 1: Download Pre-built Binary (Recommended)

Download the latest release for your platform from the [Downloads](#downloads) section above. On Windows and Linux, choose a WebView2/WebKit variant for daily use.

### Option 2: Build from Source

#### Clone with Submodules

```bash
git clone --recursive https://github.com/hiwavebrowser/hiwave.git
cd hiwave
```

#### Windows
```powershell
cd hiwave-windows

# Build variants:
cargo build --release --no-default-features --features rustkit          # RustKit hybrid
cargo build --release --no-default-features --features webview-fallback # WebView2 (stable)
cargo build --release --no-default-features --features native-win32     # Native Win32
```

#### macOS
```bash
cd hiwave-macos

# Build variants:
cargo build --release --features rustkit                  # RustKit (the only content engine on macOS)
```

#### Linux
```bash
cd hiwave-linux

# Build variants:
cargo build --release --features webview-fallback              # GTK WebKit (stable)
cargo build --release --no-default-features --features rustkit # RustKit hybrid
cargo build --release --no-default-features --features native-linux # Native
```

See each platform's README for detailed build instructions and development setup.

---

## Contributing

**We'd love your help!** HiWave is an ambitious project and there's plenty to do.

### 🐛 Found a Bug?

[**Open an Issue**](https://github.com/hiwavebrowser/hiwave/issues/new?labels=bug) — Tell us what went wrong. Include:
- What you expected vs. what happened
- Steps to reproduce
- Your OS and HiWave version

### 💡 Have an Idea?

[**Submit a Feature Request**](https://github.com/hiwavebrowser/hiwave/issues/new?labels=enhancement) — We want to hear it! Great ideas come from users.

### 🔧 Want to Code?

1. Fork the repo
2. Check the issues labeled [`good first issue`](https://github.com/hiwavebrowser/hiwave/issues?q=is%3Aissue+is%3Aopen+label%3A%22good+first+issue%22)
3. Submit a PR!

See [CONTRIBUTING.md](https://github.com/hiwavebrowser/hiwave-windows/blob/master/CONTRIBUTING.md) for development setup and guidelines.

### 📖 Improve the Docs

Documentation PRs are always welcome. If something confused you, it probably confuses others too.

---

## Support the Project

<p align="center">
  <a href="https://ko-fi.com/hiwavebrowser">
    <img src="https://img.shields.io/badge/☕_Buy_me_a_coffee-FF5E5B?style=for-the-badge&logo=ko-fi&logoColor=white" alt="Buy Me a Coffee" height="50" />
  </a>
</p>

**HiWave is free, open source, and ad-free.** We don't track you. We don't sell your data. We never will.

Building a browser from scratch is a massive undertaking. If HiWave helps you focus better or just makes you smile, consider buying us a coffee:

<p align="center">
  <strong>☕ <a href="https://ko-fi.com/hiwavebrowser">ko-fi.com/hiwavebrowser</a></strong>
</p>

Your support helps cover:
- ⏰ Development time (a LOT of it)
- 🖥️ Infrastructure and testing
- 🚀 Future features like HiWave Sync

Every coffee counts. Thank you! 💜

---

## Project Structure

```
hiwave/
├── hiwave-windows/     # Windows app (RustKit engine)
├── hiwave-macos/       # macOS app (RustKit engine)
├── hiwave-linux/       # Linux app (RustKit engine)
├── hiwave-devtools/    # Antigravity plugin & universal MCP server for Chrome-vs-HiWave introspection
├── churn-report/       # Code churn analysis tool (submodule)
├── churn-reports/      # Generated churn analysis reports
├── community/          # Ways to help and collaborate
├── docs/               # Progress pages and design records
├── scripts/, metrics/, badges/, charts/   # Metrics pipeline and its generated output
└── README.md           # You are here
```

---

## License

HiWave is licensed under the [GNU Affero General Public License v3.0 or later](LICENSE) (AGPL-3.0-or-later). The source code is owned by Aleph Null LLC; HiWave is a subsidiary of Aleph Null LLC. See [NOTICE](NOTICE).

- ✅ Free to use, modify, and distribute
- ⚠️ If you distribute HiWave, or a modified version, you must make the complete corresponding source available under AGPL-3.0-or-later
- ⚠️ If you run a modified version for users over a network, you must offer them its source (AGPL section 13)

**Earlier versions:** versions of HiWave published before the move to AGPL-3.0-or-later were released under the Mozilla Public License 2.0 and remain available under it.

**Files under MPL-2.0:** a few files contain code contributed under MPL-2.0 by an outside contributor and stay under MPL-2.0. Each is marked `SPDX-License-Identifier: MPL-2.0`, and each platform repository lists its own in its `NOTICE`. In [hiwave-macos](https://github.com/hiwavebrowser/hiwave-macos): `crates/hiwave-app/src/main.rs`, `crates/hiwave-app/src/ipc/mod.rs`, `crates/hiwave-app/src/ipc/commands.rs`, `crates/hiwave-app/src/platform/macos.rs`, `crates/hiwave-app/src/ui/inspector.html`, `crates/hiwave-app/src/ui/inspector_inject.js`, `crates/hiwave-app/src/ui/console_inject.js`, `crates/hiwave-app/src/ui/context_menu.js`.

For commercial licensing options, see [COMMERCIAL-LICENSE.md](https://github.com/hiwavebrowser/hiwave-windows/blob/master/COMMERCIAL-LICENSE.md).

---

<p align="center">
  <strong>Built with 💜 for people who want to focus.</strong>
</p>

<p align="center">
  <a href="https://www.hiwavebrowser.com">Website</a> •
  <a href="https://github.com/hiwavebrowser/hiwave/issues">Issues</a> •
  <a href="https://ko-fi.com/hiwavebrowser">Support Us</a> •
  <a href="https://twitter.com/hiwavebrowser">Twitter</a>
</p>

