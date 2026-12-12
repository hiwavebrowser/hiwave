# SCROLL-FASTPATH plan (SCROLL-LAG-5): measurement + plan, no code

For Pete (architecture call). Input to Monday's convergence with Codex's perf plan. Written 2026-12-11.

## Measurement (develop 0477c826c, live yahoo, real window on aftermath, one traced run)
Rig: SCROLL-LAG-3's (2 x 150 phased trackpad steps of 14 px at 16.7 ms, 1280x800), plus a local
trace patch (not in repo) timing each step on the page and window threads. This run: 25.2 missed
vsyncs per 100 (71/282). Chrome 148 on the same rig: 0.7-8.4.

**(a) Where scroll_view's ~5 ms per step goes** (median per step, 272 steps):
offset update + render of the scrolled frame 0.08 ms (the display list is an `Arc`, not rebuilt);
`notify_scrolled` 0.12 ms; `flush_script_dom_writes(Scroll)` **4.6 ms** (scroll-event script and the
observer ticks; most steps restyle 0 elements, so it is script, not style). The passive `wheel`
listeners around it (`fire_wheel` plus its own flush) add **5.3 ms**. One wheel step costs the page
thread ~10.2 ms, of which drawing the new frame is ~0.1 ms. Not split yet: the 4.6 ms between
scroll-event dispatch and `tick_observers`.

**(b) Does presenting wait for script/style/layout? Yes, twice.**
1. *Publish waits for the step's script.* `scroll_view` commits the scrolled frame 0.1 ms after
   pickup, but the page thread hands commits to the window only when the command ends
   (`after_page_change` -> `translate_engine_events`), after the passive wheel listeners and the
   scroll flush: **median 10.1 ms, max 69 ms** of every step.
2. *The wheel waits behind the page thread's other work.* Queue wait median 5.4 ms, max **783 ms**
   (47 steps coalesced). The blockers are live turns (10 over 16 ms, 2.35 s total, max 357 ms,
   mostly 0 timers, so rAF/relayout) and script-driven restyles on the feed (frames of 400-1,700 ms
   dispatch, 5-8.6k restyles, 2-4 full rebuilds).
3. The window side is not the problem: receive -> present median 0.2 ms, p90 5.5 ms (vsync).

End to end (wheel arrival -> presented): median 16.7 ms, p90 33 ms, max 802 ms.

## Plan: present the scroll from the window thread (Chrome's compositor-thread scrolling)
**Builds on:** scroll is already a render-time translate. `FrameCommit` carries the whole-page list
in document coordinates plus `scroll_offset` and `max_scroll_offset` (`rustkit-engine/src/lib.rs`
`render`). The presenter applies the offset (`presenter.rs` ~743, `Renderer::set_scroll_offset`),
and fixed and window-sticky content are render-time runs (`PushViewportFixed`, `PushWindowSticky`
in `rustkit-layout`). The window thread already holds the latest commit and presents it
(`hiwave-app/src/webview_rustkit.rs`: `scroll_at` ~1199, `latest_commit` ~1746, `present_latest`
~1962; `presenter.rs` `present_commit` / `present_choice`). Whole-frame raster costs 2-6 ms per
present, inside a vsync, so tiles are not needed for this.

- **Phase 0 (small, independent).** Publish the scrolled commit straight from `scroll_view`, before
  `notify_scrolled` and the flush (`page_protocol.rs` `publish_commit`). This removes ~10 ms per
  step and keeps today's ordering otherwise.
- **Phase 1 (the fast path).** The window owns the window-scroll offset during a gesture.
  `scroll_at` clamps `offset + delta` to the latest commit's max, presents the latest list at that
  offset at once, and sends the page an absolute-offset `ScrollAt`. The page adopts that offset and
  runs scroll events, script and style afterwards; its commits are drawn at the window's offset
  until the gesture ends. The page publishes "slow regions" with each commit (element scrollers,
  areas with blocking wheel listeners, Chrome's non-fast-scrollable regions); a wheel over one, or
  a sequence's first wheel with a blocking listener (WHL3), takes today's page path.
- **Later.** Inner scrollers (`wheel_element` / `relist_after_element_scroll` bake element offsets
  into the list), then tiles if rasterising whole frames ever misses vsync.

**Risks:**
- *Fixed and sticky:* render-time today, so they should hold. Check sticky inside element scrollers
  and the hit-test side (`stamp_sticky_shifts`).
- *Scroll-linked effects* (JS parallax, hide-on-scroll headers): these lag by page latency, as in
  Chrome.
- *Content the list does not yet have* (lazy images, an infinite feed growing max): shows late,
  like Chrome's checkerboarding. Clamp to the latest commit's max and let the page reconcile.
- *A script scroll mid-gesture* (`scrollTo`): commits carrying a script scroll win over the
  window's offset.
- *Hit-testing during the lag:* clicks and moves stay behind the `ScrollAt` in the same ordered
  channel (coalescing must not reorder across a click). The page hit-tests at the adopted offset,
  so a click lands on what was shown. Hover recomputes on the page's frames, which are already
  behind.
- *Frame-log comparability:* window-only presents need their own role so SCROLL-LAG numbers stay
  comparable.

## How we'd measure it
- Same rig, 3 rounds alternating develop / head / Chrome 148 (PipelineReporter): missed vsyncs per
  100 during the scroll. Bar: at or under Chrome's spread on yahoo (~1-9). Plus the trace's
  arrival -> present latency (median, p90, max).
- Yahoo's live feed changes per load (5-8.6k-restyle loads vs 0), and develop alone spread 20-37 per
  100 across SL4's rounds. Use the replay server (`tools/replay/server.py`) for the A/B, with live
  runs only to confirm.
- Correctness in the real window: a click right after a fling hits what is shown; the fixed header
  stays put; sticky holds; `scroll` events and observers still fire.
- **HID-idle caveat:** the rig's own synthetic wheel and key events reset `HIDIdleTime`, so idle is
  only meaningful at a job's first run. A job queued right after another real-window job sees our
  own events (t-sl4-table started at 257 s). The rig should record when it last posted an event and
  wait 180 s of idle not explained by its own events, or the queue should space real-window jobs
  apart.

Archived for later: `archive/scroll-hover-settle-2026-12-11` (hover held until the scroll settles,
SCROLL-LAG-4). Reapply it once the costs above are gone and hover is a bigger share.
