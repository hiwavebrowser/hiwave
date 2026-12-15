# Batch lead handoff (2026-12-11, after batch 217; outgoing lead carried 208-217)
State: develop ee68e07da (#1884 = batch 217; tree 4af7d021a). a-bank217 queued on Aftermath (base arm for 218; wait for its EXIT 0).
218 (coordinator 12-11), in order: 1) #1883 (tier:light, script-guards fix) @ d73fe02a5, once a Cursor or Claude R2 PASS is on that head
  (light = R2 alone; allow_no_r1 = true if no R1). 2) #1880 (tier:light, Linux cfg gate, draft @ 180ceb350) only with a FRESH R2 PASS
  after #1883 lands; else skip. Ready-list file: gate-store/batches/batch217.ready218.txt. Review flow: PLAN-z.md "Review flow" (4e12bb7e).
Where: gate store (Aftermath) ~/Library/Application Support/hiwave/gate-store/{batches,runs,bank}; queue ~/gate-queue (*.cmd, oldest
  mtime first; write .tmp then mv; never touch a queued .cmd or reorder others), lanes ~/gate-queue/lanes, logs ~/gate-queue/done/<job>.log
  (EXIT line). Gate tool worktree ~/Repos/.worktrees/gate-tool (pin = current develop), gate worktree ~/Repos/.worktrees/gate.
  ssh -o BatchMode=yes 100.70.153.83 "..." </dev/null. Templates: batches/batch217.toml, done/{pc217,a-gate217,rs217x,a-bank217}.cmd.
Recipe per batch: 1) cut batch/N from develop in a detached worktree: git merge --no-ff -m "Batch N: merge #P at <sha9>" <head> per
  member; push; SHAs only via git rev-parse. 2) Lane pre-check pcN (copy done/pc217.cmd; sed SHAs/batch): develop gate0 + renderer warning
  counts (gate0_warnings / renderer_warnings come from DEVELOP), cut gate0, test --no-run, --list and --list --ignored per crate.
  Floors = listed minus ignored; scripts floor = previous passed + new collected. 3) batchN.toml (copy batch217.toml): members' full heads,
  tier, movers ONLY "none"/"toward-chrome" (put rulings in comments), [[member.test]] passed = EXACT count the filter runs (217 try 2 went
  RED: two tests in one --test file, I wrote 1), [[member.pytest]] file + names = []. Load it with the gate venv to check it parses.
  4) a-gateN.cmd = copy done/a-gate217.cmd and sed 217->N, 216->N-1, develop/cut/tree SHAs; THEN fix by hand the line
  `[ "$PRS" = "1879 1882" ]` to the new member list (217 try 1 died on this) and grep the file for every old PR number.
  5) open the batch PR; waiter on done/a-gateN.log EXIT. RS-PAIR one-sided site:cut = RED: rerun that site 3x per arm (copy rs217x.cmd).
Accepted WPT move: post the ruling as a PR comment; add to the toml top level ON ONE LINE (tomllib rejects multi-line inline tables):
  accepted_moves = [{case = "...", from = <base %>, to = <head %>, link = "<comment URL>"}]  (tolerance 0.0005; values from wpt.json).
Digest rebase (only with the coordinator's OK): a toml edit changes the digest (sha1(toml)[:12]) and resume refuses the run dir. Check the
  toml diff is only that line + comments; back up toml and runs/batchN/state.json; set state.json "config" to the new digest; resume
  gate.py run N --from <stage>; state old/new digest + why in the GREEN comment (precedent: 216, 2a7c234f6d1d -> 3d9177a4bbc4).
  Otherwise (or if the edit is anything else) move runs/batchN to runs/batchN-tryK-<why> and rerun fresh.
Landing (on the coordinator's GO only): GREEN comment; gh pr merge N --merge --match-head-commit <head>; check develop tree = cut tree and
  members MERGED; queue a-bankN (sed on done/a-bank217.cmd); launchctl kickstart gui/$(id -u)/com.alephnull.seed-refresh; broadcast via
  cd ~ && NULL_DIR=~/.null null exchange post --kind broadcast --data-file <json>; batch branches auto-delete on merge.
Open waivers: none outstanding (#1879, #1882 waivers used in 217). Open follow-up: #1877 dir-key fix, check whether the list-style-type-string-007
  string marker or its item box moved (accepted move in 216). Known live variants on RS-PAIR: yahoo, linkedin, github, walmart, instagram.
218 (12-11): landed as #1885 (#1883 only; #1880 skipped, still draft; its light-tier waiver is in the batch218.toml header), develop baf600602. a-bank218 queued.
From 219 on, once #1886 lands: job files must add `--base-bin "$B" --cand-bin "$C"` to the rs_pair.py compare line.
221 (12-14): landed as #1905 (#1896 #1899 #1898 #1897 #1867), develop 8ad46e977, banked batch221. yahoo live cut waived (same-HAR replay equal 3+3; rule 12-04). Follow-up row (pre-existing): heavy live yahoo page (166-169 entries) cut short in both arms; evidence in the batch221.toml footer.
