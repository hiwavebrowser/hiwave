# Config receipt: aftermath lanes runner, before the restart (12-05)

- Live process: `aftermath_lanes.sh`, started about 9 h before this receipt; 187 lines in `lanes.log`. The script it runs is `aftermath_lanes.sh.live` (sha256 in `process.txt`): the version from before #1659, which has an integer load gate and no pid-file adoption.
- Its environment had no Homebrew directory on PATH, so lane jobs that need node failed (ZeuzGb's Chrome arm, 12-04). PATH was not readable from `ps` for this receipt.
- State at restart: no lane job running, one job queued (`web1000-hang-stages-run.cmd`), and lanes holding for a timed c2x run.
- Change: stop this process by PID, then start the landed `scripts/gate/aftermath_lanes.sh` (develop, #1659) with `/opt/homebrew/bin` on PATH.
