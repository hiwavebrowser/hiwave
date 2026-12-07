# PINGFANG-VARIABLE-MASTER: measurement and plan

Status: measurement and plan only. No engine code until the coordinator reads this.
Measured 2026-12-07 on develop 98ba203ad.
- Chrome: Chrome for Testing 148.0.7778.216.
- Core Text: through Swift probes on this MacBook.

## 1. What is wrong

PingFang text in RustKit is narrower than in Chrome. Its ink (weight) is not.

**Test strings** (24px; 13 Han characters `中文网页浏览器测试汉字排版`, 26 Latin characters `Hamburgefonstiv 0123456789`; widths are span widths, ink is the summed darkness of the span box):

| family / weight | Chrome w | RustKit w | delta | Chrome ink | RustKit ink |
|---|---|---|---|---|---|
| 'PingFang SC' 400 Han | 316.062 | 312.000 | -4.06 | 2442.1 | 2441.9 |
| 'PingFang SC' 400 Latin | 342.844 | 334.707 | -8.14 | 1936.2 | 1939.0 |
| 'PingFang SC' 500 Han / Latin | 316.062 / 348.469 | 312.000 / 340.344 | -4.06 / -8.13 | 3007.7 / 2358.4 | 3010.7 / 2359.0 |
| 'PingFang SC' 600 Han / Latin | 316.062 / 359.031 | 312.000 / 350.882 | -4.06 / -8.15 | 3367.5 / 2637.1 | 3366.6 / 2637.0 |
| sans-serif 400 Han (PingFang as fallback) | 316.062 | 312.000 | -4.06 | 2442.1 | 2441.9 |
| system-ui 400 Han (.PingFangUIDisplaySC) | 297.047 | 297.045 | 0.00 | 2302.9 | 2302.9 |

What the table shows:
- The gap is a constant 0.3125px per character at 24px (0.32 at 16px). That is 1.3% to 2% narrow, for Han and Latin alike, at every weight, whether PingFang is named or reached as a fallback.
- Ink already matches wherever RustKit picks the same face as Chrome. This is an advance (metrics) bug, not a weight or rendering bug.
- system-ui is unaffected. Its kanji come from the `.PingFangUI*` system faces, which already match.

**Cause, confirmed with Core Text directly.**
- `CTFontCreateWithName("PingFangSC-Regular")` returns a named instance whose `hmtx` advances are 1em per Han character (312.000).
- The same face built from the font file's own descriptors (`CTFontManagerCreateFontDescriptorsFromURL` on `PingFangUI.ttc`) gives Chrome's advances at every named weight: Han 316.056, Latin 342.819 for Regular.
- A variation dictionary on the named instance does not help: Core Text snaps `wght` 400 back to the static metrics (`wght` 400.01 does not snap; that is how this was first found).
- Ink is identical between the two instances (Regular 2087.2 vs 2087.4 in a CG bitmap). So fixing it changes positions, not glyph shapes.
- Chrome (Skia) evidently builds its typeface from the font file data, so it never sees the named-instance metrics.

## 2. What else uses it (census)

**Every installed face with variation axes** (46 faces; PostScript names not starting with `.`), comparing advances created by name against advances created from the file's descriptors:
- Only **PingFang** differs: 24 faces, which are SC, TC, HK and MO in Ultralight, Thin, Light, Regular, Medium and Semibold, all from `PingFangUI.ttc`. Each is 0.312px/char wider from the file at 24px.
- The other 22 variable faces give identical advances either way. A general "create from the file" rule therefore changes PingFang only, on this OS build.
- Dot-prefixed system UI faces (`.SFNS`, `.PingFangUI*`) are not in scope. They come from the system-font APIs and already match Chrome.

**Real sites** (first viewport, Chrome on a HAR replay of `realsite.mjs chrome` captures, `CSS.getPlatformFontsForNode` glyph counts):

| site | PingFang glyphs | other faces | how PingFang is reached |
|---|---|---|---|
| baidu.com | 270 of 372 (73%) | ArialMT 96, icon fonts | fallback under `Arial, sans-serif` (36 elements), named (3) |
| sina.com.cn | 524 of about 1,236 (42%) | STSongti-SC 537, Times 115, Arial Narrow 60 | fallback under `SimSun, 宋体, "Arial Narrow", HELVETICA` |
| 163.com | 894 of 895 (about 100%) | n/a | named: `-apple-system, "PingFang SC", "Hiragino Sans GB", …` |

So both routes are on the hot path of Chinese sites: Core Text's cascade under a Latin primary returns the static `PingFangSC-Regular`, and so does a named `PingFang SC`. A 1.3% to 2% narrow line wraps later than Chrome's. Navigation bars and headline lists (163's whole first viewport) drift right-to-left by up to several px per line, and line breaks can move.

**Board baseline on develop for these 3 sites** (`realsite_board.py`, custom sites file, headless oracle):
- baidu 3/3 (looks-right 6.0%)
- sina 2/3 (looks-right 30.6%)
- 163 1/3 (readable 77.9%, looks-right 20.6%)

sina and 163 had their settle cut short, so they are timing-bound: compare them across several runs, not one.

## 3. Two side findings (separate rows, not part of this fix)

- **FALLBACK-WEIGHT-500:** `font: 500 24px sans-serif` on Han. Chrome draws `PingFangSC-Medium` (ink 3007.7); RustKit draws Regular (ink 2441.9). Helvetica has no Medium, so our primary resolves to Regular and the cascade face inherits Regular. Chrome asks for the fallback at the requested weight. 600 is right (both Semibold) and 300 is right (both Light). This is a real ink-weight gap on sites using `font-weight: 500` over Latin primaries.
- **PINGFANG-300-THIN:** `font: 300 24px 'PingFang SC'` (named). Chrome picks `PingFangSC-Thin` (ink 1452.5, Latin 333.42); RustKit picks Light (ink 1855.4). As a fallback under sans-serif at 300, Chrome picks Light, same as us. This is a family-matching difference for the named family only; it needs Chrome's font-matching rule for PingFang's six weights before any change.

## 4. Which path changes

All of it is in `crates/rustkit-text/src/macos.rs`. No layout or renderer code changes.

1. **New `fn file_instance(font: &CTFont) -> Option<CTFont>`.**
   - It applies only when the face has variation axes, has a `kCTFontURLAttribute`, and its PostScript name does not start with `.`.
   - It creates the same PostScript name from `CTFontManagerCreateFontDescriptorsFromURL(url)` at the same size, and `None` otherwise.
   - Results are memoised per (PostScript name, size bits) in a thread-local map, bounded like `FOUND`. The descriptors per URL are memoised once; `PingFangUI.ttc` holds about 30 faces.
2. **Apply it where a platform face is created for text:**
   - `family_face` (weighted family lookup: layout and paint for a named family);
   - `named_font` and `create_font` (family lists, `GlyphRasterizer::with_style`, `TextShaper`);
   - `cascade_font` (fallback under any primary; the kana opsz fix on fix/kana-fallback-advance sits in the same function, so this lands after it or merges with it).
3. **Nothing else needs to change:**
   - `intern_face` and `face_font` key faces by PostScript name, which does not change, and they store whatever face they are given.
   - The glyph cache keys by family and face choice, so the atlas needs no change. Ink is identical, so cached rasters from before would even be pixel-equal. Advances come from the new face.
   - Web fonts (`webfonts`) and system UI faces are untouched.

**Risk.**
- Every PingFang text run on every page gets wider by 0.32px/char at 16px. That is the intended change, and it moves line breaks.
- No other face changes on this OS build, but the census is per machine and OS. A test should pin both the PingFang widths and "no other variable face changes", so a future macOS that adds variable faces is caught by a test rather than in the field.
- Cost: one extra Core Text creation per (face, size), memoised. A per-call hot-path read is avoided because the face is replaced at creation.

## 5. Tests and evidence for the implementing PR

**Red first** (Chrome 148 values above, 16px and 24px):
- `'PingFang SC'` 400/500/600, Han and Latin span widths;
- sans-serif Han (fallback route);
- system-ui Han unchanged (guard).

Advances within 0.01px per character.

**Guard test:** for every installed non-dot face with variation axes, creation from the file and creation by name agree except for the PingFang family list (the census as a test). This holds the scope down.

**Ink:** element ink within 0.5% of Chrome for 400/500/600 rows (it already is; the test keeps it so).

**Before/after:**
- Board on baidu, sina and 163, several runs each because two are timing-bound.
- Campaign and live fixtures must be unchanged outside PingFang text.
- Suites: rustkit-text, rustkit-layout, engine headless lib, renderer.

**Size:** about 60 to 90 lines of code plus tests. It touches the shared face-creation path, which is why this is a plan first.

## 6. Open questions for the coordinator

1. **Scope:** apply the file-instance rule to every variable named face (generic, today changes only PingFang), or only to the PingFang family list (narrow and explicit)? Recommendation: generic plus the guard test, because it is the rule Chrome follows and the test keeps it honest.
2. **Order:** after fix/kana-fallback-advance lands (same function, `cascade_font`), or folded into one PR?
3. **Side rows:** file FALLBACK-WEIGHT-500 (ink-weight gap, likely more visible than this one on sites with 500 text) and PINGFANG-300-THIN as separate rows?
