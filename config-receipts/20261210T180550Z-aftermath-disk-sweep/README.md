# DISK-SWEEP launchd job, aftermath

Installed from hiwave-macos PR #1852 @ 0b3f00d8743235666876ab324c53cfad023f2264 (scripts/maint/install_disk_sweep.sh; files checked by git blob hash).
Every 6 h (StartInterval 21600, Pete 12-10). Floor: 150 GB. Queues: ~/Repos/gate-state/queue.
before-*/: what was loaded before each install (none before the first). installed.plist and launchctl-print-after.txt: the live job after install.
