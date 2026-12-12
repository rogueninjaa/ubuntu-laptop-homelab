# Running the audit

## Five-minute offline tour

From the project directory on a Linux computer with Python 3.10 or later, run these individually. The examples contain synthetic data.

```sh
python3 audit.py report examples/before.json
python3 audit.py health examples/before.json --config examples/config.json
python3 audit.py diff examples/before.json examples/after.json --config examples/config.json
python3 audit.py health examples/after.json --config examples/config.json --json
```

The first health check has no findings. The comparison shows a new TCP listener on port 8080, a failed unit, a container stopping and disk usage growing from 60% to 85%, plus a new reboot request. Health also flags the pending reboot and reports a gap in SMART coverage. The last two commands return 2 because the synthetic service is down.

## First live run

Run from the repository root in the existing checkout on the workstation. Both ends need Python 3.10+ with its standard library. The client uses Linux file locking, a POSIX shell and OpenSSH. Create an alias in your own `~/.ssh/config` if needed. Use an ordinary SSH login first and verify the server fingerprint through a trusted channel. Host keys must already be known. A password login can work interactively. Scheduled checks require working noninteractive authentication.

Ubuntu supplies most readings through procfs, sysfs, systemd, coreutils, util-linux and iproute2. Optional sources include udevadm, apt-get, Docker, Compose, Podman, ufw, smartctl and dig. Check which sources your account can read before relying on them.

```sh
./collect.sh
sh collect.sh myserver
./collect.sh myserver --format both
./collect.sh myserver-ts --format json
```

The last example requires the separate Tailscale alias. The first two forms are equivalent. Each defaults to a new Markdown file beside the script. The other formats are `json` and `both`. The latter renders both views of the same measurement. The path printed by the command includes a UTC timestamp, SSH alias and random suffix. Replace the capitalized filenames below with the printed paths.

```sh
python3 audit.py report FIRST.json
python3 audit.py health FIRST.json --config examples/config.json
python3 audit.py diff FIRST.json SECOND.json --json
python3 audit.py check --host myserver --config examples/config.json
```

Use the same alias for both captures. Each alias has its own policy and history, even if two routes reach the same machine. The comparison checks both the alias and the remote hostname. After a rename, start fresh history with a matching alias and hostname. A baseline with the old identity will fail comparison. Old Markdown reports remain readable. Start a new JSON history for comparisons.

## Interpreting results

- `collect` saves a validated snapshot. A successful save can include inaccessible probes.
- `report` prints Markdown for one saved JSON file. `health` checks saved observations offline. SSH success means the SSH session succeeded at collection time. Use `check` for current connectivity.
- `diff` compares snapshots in timestamp order. It skips measurements missing on either side and lists those gaps. An empty successful list is valid evidence of absence.
- `check` performs a fresh collection, health check and comparison. It saves JSON under `private/history/ALIAS/`. By default it compares with the previous successful capture there. The first run records a starting point. Manual `collect` files are independent.
- `--json` on health, diff and check returns the alias, collection time, and applicable `health` or `changes` arrays. Each finding has `level`, `code` and `message`. When SSH fails during check, the timestamp is null. No fabricated snapshot replaces the last successful one.

Exit codes are 0 for success or information only, 1 for warnings, 2 for critical findings, and 3 for collection, input, storage or notification errors. Python's argument parser also uses 2 for invalid CLI syntax and prints usage to stderr. A connection failure produces a critical `ssh_failed` finding in check and an operational exit of 3. Other operational errors use stderr. Treat an SSH failure as a failed collection path, which may involve credentials, connectivity or host verification.

## Offline tests and troubleshooting

```sh
python3 -m unittest discover -s tests -v
python3 -m compileall -q audit.py inventory.py rules.py probe.py tests
python3 -m tabnanny audit.py inventory.py rules.py probe.py tests
sh -n collect.sh
shellcheck -s sh collect.sh
```

ShellCheck is a development tool. The [CI workflow](../../.github/workflows/ci.yml) defines checks on pushes and pull requests. Tests use temporary folders, fake SSH, synthetic system readings and mocked HTTP. They exercise the user-facing commands, policy decisions, malformed inputs, private storage, retention and notification behavior.

| Symptom | What to check |
| --- | --- |
| SSH failure | Run `ssh myserver` directly for the detailed client error. Check the alias, network, host key and login method. The collector limits connection setup to 10 seconds and the whole session to 120 seconds. |
| Unexpected SSH response | Verify Python versions and check whether shell startup files print text during noninteractive SSH sessions. |
| Docker, UFW, journal or SMART unavailable | Review account permissions and available commands. Leave the gap visible if access is intentionally restricted. Docker socket access is highly privileged. |
| DNS unknown or failed | Check that dig is available and the host actually serves DNS on loopback. A local answer alone cannot verify a client's path to Pi-hole. |
| APT list looks stale | The tool uses local metadata. Follow the separate [maintenance procedure](../../UPDATES.md) when refreshing it is appropriate. |
| Unexpected changes | Compare the original snapshots. DHCP addresses, temporary interfaces, on-demand units, dynamic ports and block-device names may legitimately change. |

This version targets Ubuntu and the documented command formats. UFW visibility does not cover independent nftables policies. A SMART pass is a summary of device health. Reused image tags can hide image-content changes. The collector is sequential, so data can change during a run. A future version could add stable device identifiers without exposing serial numbers, compare image digests and support custom DNS targets. I would measure false positives on real snapshots before adding more rules.

[Home](../../README.md) · [Audit guide](../../AUDIT.md) · [Maintenance](../../UPDATES.md)
