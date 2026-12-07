# PINGFANG-300-THIN: design note (measure first, no engine code yet)

atlas-impl, 2026-12-07. Chrome for Testing 148.0.7778.216, headless oracle, `CSS.getPlatformFontsForNode`.

## 1. The row is wider than PingFang

`font: 300 'PingFang SC'` drawing Thin is one case of a general difference. Chrome matches a **named** family differently from our `family_face`. 17 installed families × weights 100–900 at 20px (153 cases) compared with our resolver's rule (Core Text nearest `kCTFontWeightTrait` plus the two CSS corrections in `family_face`) gives 12 differences:

| family | weight | ours | Chrome |
|---|---|---|---|
| PingFang SC (and TC) | 300 | Light | **Thin** |
| Helvetica Neue | 300 | Light | **Thin** |
| Helvetica Neue | 900 | CondensedBlack | **Bold** |
| Avenir Next | 300 | Regular | **UltraLight** |
| Futura | 900 | CondensedExtraBold | **Bold** |
| Hiragino Sans | 300…900 | W2…W8 | **W3…W9** (one step heavier at every weight, 400 included) |

The other 11 families match: Avenir, Gill Sans, Optima, Hiragino Sans GB, Songti SC, Heiti SC, Baskerville, Didot, Menlo, Arial and Georgia.

Hiragino Sans is the largest of these. It is a common Japanese stack entry (`"Hiragino Sans"`, `ヒラギノ角ゴシック`), and at 400 we draw W3 where Chrome draws W4.

"Ours" here is a Swift replica of `family_face`. The red test will confirm it on the real resolver.

## 2. Chrome's rule (reproduces 153/153)

1. Take the family's members from AppKit `NSFontManager availableMembersOfFontFamily:`. Each member gives a name, an AppKit weight (0–15) and trait bits.
2. Drop the members whose traits do not fit:
   - italic or upright, whichever was not asked for;
   - any width trait (condensed, compressed, narrow or expanded) when the style asks for normal width.
3. Map the AppKit weight to CSS: 2→100, 3→200, 4→300, 5→400, 6→500, 8→600, 9→700, 10→800, 11→850, 12→900.
4. Run CSS font matching for weight (css-fonts-4 §5.2) over those values. When two members have the same value, the first in AppKit's order wins.

Why PingFang 300 is Thin: Thin and Light both have AppKit weight 3 (CSS 200). 300 walks down to 200 and finds two faces, and Thin comes first in AppKit's list.

Why Hiragino Sans is heavier: AppKit weights W3=4 and W4=5, so 400 is W4.

Why the 900s are Bold: the Condensed faces are filtered out by width before weight is considered.

The same Blink matcher (`MatchNSFontFamily`: nearest AppKit weight, ties toward the weight further from 6, no bold-mask penalty) gets 152/153; it misses Avenir Next 300. The CSS-over-AppKit-weights form above fits all 153.

**Fallback faces are not matched this way.** Under sans-serif at 300, Chrome's Han fallback is PingFang **Light**, the Core Text nearest-trait answer. FALLBACK-WEIGHT-500 (fix/fallback-weight) already uses `family_descriptor_font` for that route. Only the named-family route changes here.

## 3. Why a design note and not a fix

- **No Core Text equivalent for the AppKit weight.**
  - The OS/2 `usWeightClass` is 500 for every PingFang face (variable font).
  - `kCTFontWeightTrait` does not determine it either. Heiti SC Light has trait 0.0 but AppKit weight 3. Hiragino W3 has 0.0 and weight 4.
  - So the rule needs AppKit: `NSFontManager` through `objc_msgSend` from rustkit-text. That crate has no objc or AppKit dependency today, so this is a new framework link and new unsafe FFI.
- **Shared path:** `family_face` resolves every named family for layout and paint. Every `font-weight` on a named multi-weight family goes through it.
- **Size:** about 120–160 lines:
  - FFI to `availableMembersOfFontFamily` (memoised per family);
  - the CSS matcher;
  - creating the chosen face by PostScript name, then `canonical`;
  - tests.

## 4. Proposed change (for the coordinator)

1. Add `appkit_family_members(family) -> Vec<(ps_name, appkit_weight, traits)>`.
   - Memoised per family.
   - Calls `objc_msgSend` with `NSFontManager sharedFontManager` and `availableMembersOfFontFamily:`, linking AppKit.
   - An empty list means the family is not installed, so the caller falls back to today's path.
2. `family_face` filters by style and width, then runs CSS weight matching over the mapped AppKit weights.
   - It creates the winner with `named_font(ps)` → `canonical`.
   - The two Core Text corrections become unnecessary and are removed.
   - Synthetic bold and italic stay as they are today (decided by the caller from the face's traits).
3. Leave `family_descriptor_font` (fallback route) unchanged.

**Red test, Chrome 148 values:** the 12 differing cases above, checked by face PostScript name through the layout resolver. Plus guard rows: Avenir 600→Heavy, Heiti SC 400→Light, Futura 400→Medium, Georgia 500→Regular.

Italic is not measured yet. It gets measured, and its Chrome rows are added, before code.

**Risk:**
- Japanese pages naming Hiragino Sans get one weight step heavier at every weight. That matches Chrome, but it moves ink on those pages.
- A per-family AppKit call happens once per family per process.

## 5. Questions

1. Is AppKit FFI in rustkit-text acceptable (link AppKit, raw `objc_msgSend`, no new crate)? Or should rustkit-text add the `objc2-app-kit` crate (a new dependency, which needs a THIRD_PARTY_NOTICES entry)?
2. Should the row's scope become NAMED-FAMILY-MATCH (all 12 cases), or stay PingFang/Thin only? A PingFang-only special case would leave the Hiragino 400 gap. I recommend the general rule.
