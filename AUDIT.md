# Auditing a small Ubuntu server

This tool grew out of a shell script that collected evidence for my homelab notes. A single report tells me what is on a server. Two reports let me check what a maintenance window changed. A small policy file tells me what I expect to be working today.

For example, if a service failed yesterday and is still down, today's comparison can be quiet while today's health check still reports a critical problem. If Docker becomes unreadable, I want a visibility warning instead of a list of imaginary container removals.

## Five-minute offline tour

From the project directory on a Linux computer with Python 3.10 or later, run these individually. The examples contain synthetic data.

```sh
python3 audit.py report examples/before.json
python3 audit.py health examples/before.json --config examples/config.json
python3 audit.py diff examples/before.json examples/after.json
python3 audit.py health examples/after.json --config examples/config.json --json
```

The first health check has no findings. The comparison shows a new TCP listener on port 8080, a failed unit, a container stopping and disk usage growing from 60% to 85%. Health also flags the pending reboot and reports a gap in SMART coverage. The last two commands return 2 because the synthetic service is down.

## How it works

```mermaid
flowchart LR
    A[collect.sh or audit.py check] --> B[OpenSSH client]
    B -->|One verified SSH session| C[probe.py on Ubuntu]
    C -->|JSON via stdout| D[inventory.py validation]
    D --> E[Private timestamped inventory]
    E --> F[Markdown report]
    E --> G[rules.py health]
    E --> H[rules.py diff]
    I[Previous snapshot or approved baseline] --> H
    J[Per-alias policy] --> G
    J --> H
    G --> K[Text or JSON findings]
    H --> K
    K -. Optional counts only .-> L[ntfy]
```

[collect.sh](collect.sh) retains the shell entry point. [audit.py](audit.py) drives SSH, local storage, scheduling options and output. It streams [probe.py](probe.py) through standard input to Python in isolated mode with bytecode writing disabled. No agent, database, remote script installation or root login is required. [inventory.py](inventory.py) validates the response and renders both outputs. [rules.py](rules.py) compares typed values without running commands. That separation lets tests exercise decisions entirely offline.

## First live run

Use the existing checkout on the workstation. Both ends need Python 3.10+ with its standard library. The client uses Linux file locking, a POSIX shell and OpenSSH. Create an alias in your own `~/.ssh/config` if needed. Use an ordinary SSH login first and verify the server fingerprint through a trusted channel. Host keys must already be known. A password login can work interactively. Scheduled checks require working noninteractive authentication.

Ubuntu supplies most readings through procfs, sysfs, systemd, coreutils, util-linux and iproute2. Optional sources include udevadm, apt-get, Docker, Compose, Podman, ufw, smartctl and dig. Check which sources your account can read before relying on them.

```sh
cd ~/Documents/homelab
./collect.sh
sh collect.sh myserver
./collect.sh myserver --format both
./collect.sh myserver-ts --format json
```

The first two forms are equivalent. Each defaults to a new Markdown file beside the script. The other formats are `json` and `both`. The latter renders both views of the same measurement. The path printed by the command includes a UTC timestamp, SSH alias and random suffix. Replace the capitalized filenames below with the printed paths.

```sh
python3 audit.py report FIRST.json
python3 audit.py health FIRST.json --config examples/config.json
python3 audit.py diff FIRST.json SECOND.json --json
python3 audit.py check --host myserver --config examples/config.json
```

Use the same alias for both captures. Each alias has its own policy and history, even if two routes reach the same machine. The comparison checks both the alias and the remote hostname. A rename requires a new history or a reviewed baseline. Old Markdown reports remain readable. Start a new JSON history for comparisons.

## First field test

On 12 December 2026 I ran the collector against my Ubuntu 26.04.1 LTS server through an ordinary SSH account. The JSON passed schema validation and regenerating the Markdown from it produced an exact match. The run exercised the hardware, storage, network, systemd, local DNS, APT and reboot checks.

The Docker service was visible through systemd while Docker and Compose denied access to workload details. UFW also denied access, and the SMART and Podman probes lacked a required command or system file. These results illustrate why I track data availability separately from service health.

I used the first inventory to start the rolling history and ran `check` again three minutes later. The comparison skipped Docker, Podman and UFW because neither snapshot had those readings. It found no changes in the comparable data. Both snapshots showed a pending reboot, so health still returned a warning. This verified the distinction between a persistent issue and a new change. Testing a deliberate change on the server remains a future exercise.

## Interpreting results

- `collect` saves a validated snapshot. A successful save can include inaccessible probes.
- `report` prints Markdown for one saved JSON file. `health` checks saved observations offline. SSH success means the SSH session succeeded at collection time. Use `check` for current connectivity.
- `diff` compares snapshots in timestamp order. It skips measurements missing on either side and lists those gaps. An empty successful list is valid evidence of absence.
- `check` performs a fresh collection, health check and comparison. It saves JSON under `private/history/ALIAS/`. By default it compares with the previous successful capture there. The first run records a starting point. Manual `collect` files are independent.
- `--json` on health, diff and check returns the alias, collection time, and applicable `health` or `changes` arrays. Each finding has `level`, `code` and `message`. When SSH fails during check, the timestamp is null. No fabricated snapshot replaces the last successful one.

Exit codes are 0 for success or information only, 1 for warnings, 2 for critical findings, and 3 for collection, input, storage or notification errors. Python's argument parser also uses 2 for invalid CLI syntax and prints usage to stderr. A connection failure produces a critical `ssh_failed` finding in check and an operational exit of 3. Other operational errors use stderr. Treat an SSH failure as a failed collection path, which may involve credentials, connectivity or host verification.

## Inventory v1

The [before](examples/before.json) and [after](examples/after.json) files are complete examples. The executable schema is `SHAPES` plus the validation functions in [inventory.py](inventory.py). Every document has exactly five fields.

| Field | Meaning |
| --- | --- |
| `version` | Integer 1 |
| `host`, `hostname` | Requested SSH alias and Linux host name. Each starts with an ASCII letter or digit, followed by up to 127 letters, digits, dots, underscores or hyphens. |
| `collected_at` | Workstation UTC time when collection finished, formatted as `YYYY-MM-DDTHH:MM:SSZ` |
| `probes` | Object with all of the keys below |

Every reading uses one of these shapes.

```json
{"status":"ok","data":[]}
```

```json
{"status":"unavailable","reason":"permission denied"}
```

```json
{"status":"error","reason":"command timed out"}
```

A skipped measurement uses `{"status":"disabled","reason":"disabled by policy"}`. Older v1 inventories remain readable. The first example stands for a successful list probe with zero rows. Missing utilities, denied access and absent data usually produce `unavailable`. Unexpected exits, timeouts and invalid command output produce `error`. A malformed optional value received over SSH becomes a probe error. A broken envelope, unknown version, truncated probe set or invalid saved file fails validation. The size limit is 4 MiB per input. Duplicate keys, control characters in values, invalid types, duplicate record identities and out-of-range ports are rejected.

| Probe | Successful data |
| --- | --- |
| `os`, `kernel`, `architecture`, `model` | Strings for Linux release, running kernel, architecture and computer model |
| `processor`, `modules` | Object with model string and integer logical CPU, thread and core counts. Modules maps selected firmware keys to strings. Module sizes are bytes and speeds are MT/s. Firmware can report nonexistent slots. |
| `cpu_percent`, `uptime_seconds`, `load` | Aggregate CPU busy percentage over about one second, counting idle and I/O wait as idle. Uptime is an integer. Load is an array of 1, 5 and 15 minute averages. |
| `memory` | Integer bytes in total, available, swap_total and swap_free. Markdown estimates RAM used as total minus available and swap used as total minus free. |
| `disks`, `filesystems` | Arrays of block devices with name, type, size in bytes, nullable fstype and mountpoint, and mount rows with mount, size, used, available in bytes and integer percent from df. Temporary, loop and compressed filesystem exclusions vary by probe. |
| `interfaces` | Array of name, state, sorted CIDR addresses and nullable integer speed_mbps. Negotiated link speed can differ from file throughput. |
| `listeners` | Array of protocol (tcp or udp), local address, port and visible process names. A listening socket alone says nothing about reachability from outside. |
| `services`, `installed_services`, `timers` | Object of running and failed unit-name arrays, array of service unit files, and array of timer display lines for reference |
| `docker`, `podman`, `compose` | Container rows with name, image, state, display status and sorted ports including published mappings. Compose rows provide name, status and configuration file paths. |
| `updates`, `reboot` | Array of packages APT proposes installing or upgrading in a simulated dist-upgrade using cached indexes. Boolean presence of Ubuntu’s reboot-required marker. |
| `firewall` | UFW active/inactive state and hexadecimal SHA-256 digest of verbose status with comments stripped. Changes to policy text change the digest. |
| `smart` | Disk names mapped to SMART overall pass/fail booleans. Null denotes an unknown disk result when other results were readable. |
| `ssh_failures_24h` | Count of selected OpenSSH failure messages among at most the latest 5,000 visible SSH service journal entries in 24 hours. Empty or inaccessible journals are reported as unavailable. |
| `ssh`, `dns` | Boolean evidence of SSH transport and a local DNS check. The DNS probe uses dig against 127.0.0.1 for example.org A and looks for a nonzero IPv4 answer. It may generate an upstream DNS request. |

## Configuration and findings

```sh
mkdir -p -m 700 private
cp -n examples/config.json private/config.json
chmod 600 private/config.json
python3 audit.py check --host myserver --config private/config.json
```

Edit the copy under `hosts`. Alias names are exact. The CLI reads `private/config.json` automatically when present. An explicit `--config` replaces that file for the command. For myserver I expect SSH, Pi-hole, Samba and Tailscale to run. I have no Docker workloads and have not configured a host firewall. Missing Docker or UFW readings are informational for this setup. Add only containers you expect to stay up. Unlisted aliases use built-in defaults. Unknown settings and misspelled severity codes are errors.

| Per-host setting | Default and behavior |
| --- | --- |
| `disk_warning`, `disk_critical` | 80 and 95. Alert at or above each percentage. Warning must be lower than critical. |
| `disk_growth` | 10 percentage points on the same mount. Going from 60 to 70 triggers this rule, going from 60 to 66 does not. |
| `memory_min_mib` | Warn below 512 MiB available. Zero disables that threshold. |
| `services`, `containers` | Empty arrays. List full systemd names including .service and exact Docker container names. |
| `probes` | Map probe names to `required`, `optional` or `disabled`. See below. |
| `dns` | True. False disables the DNS probe and its health findings. |
| `retention` | 0 disables cleanup. To prune, specify an integer count of at least 2 and also pass `--prune`. |
| `severity` | Empty object. Override individual codes, for example `{"port_opened":"critical","reboot_pending":"info"}`. |

Required means missing evidence triggers a warning. By default this covers SSH, local DNS, systemd services, filesystems, memory and reboot status. Configuring expected containers also requires Docker. SSH transport is mandatory. The personal policy additionally requires kernel and APT readings for maintenance. Other probes default to optional. A confirmed SMART failure is critical even when collecting SMART is optional. Disabled probes never run and are ignored in health and diff under that policy. Use `"probes": {"podman": "disabled"}` to skip Podman. For this laptop the private policy covers both SSH aliases. The public example shows the LAN alias.

The maintenance diff reports changed APT package-name sets and reboot flag transitions. A changed proposal can also reflect refreshed package indexes. Verify actual installation in the APT transaction history. See the [maintenance procedure](UPDATES.md) for the firewall review, disk checks and reboot sequence.

Default codes are grouped by severity below. Rules for missed readings apply independently of healthy values.

| Level | Finding codes |
| --- | --- |
| info | updates_changed, reboot_changed, first_run, coverage_gap, port_closed, service_added, service_started, service_recovered, container_added, interface_changed, mount_changed, os_changed, kernel_changed, hardware_changed |
| warning | port_opened, service_removed, service_stopped, container_removed, container_changed, disk_growth, firewall_changed, disk_high, memory_low, reboot_pending, probe_error, expected_unknown |
| critical | service_failed, expected_service, expected_container, dns_failed, ssh_failed, firewall_disabled, disk_full, smart_failed |

Diff compares listener sets by protocol, address and port, independent of process visibility. Installed units and running/failed transitions are separate. Containers are keyed by engine and name. It compares image references, state and port mappings, ignoring elapsed time in display status. Interfaces use name, addresses, state and speed. Hardware comparisons cover CPU, architecture, model, firmware memory details and block device layout. A change from active to inactive UFW is critical. CPU samples, memory usage, clock time, load and timers are excluded from change detection.

Health flags all failed units and checks that expected units and containers are running. It also evaluates disk, available memory, reboot, DNS, SSH and SMART results. Inaccessible required readings produce a warning. Other unavailable readings produce an informational gap. Errors in optional probes are informational. Required probe errors produce warnings. The same incident can appear in both health and changes.

## Approved baselines and cleanup

After reviewing a successful capture, copy its JSON file to a distinct location outside rotating history. Choose a fresh filename for each approval.

```sh
mkdir -p -m 700 private/baselines
cp -n FIRST.json private/baselines/myserver-v1.json
python3 audit.py check --host myserver --config private/config.json --baseline private/baselines/myserver-v1.json
```

Use the baseline flag on every run that should compare to that fixed version. An ordinary rolling comparison highlights the first appearance of a change. The fixed comparison keeps showing it until the configuration is restored or you approve another baseline.

The optional `--prune` flag removes older matching JSON snapshots from this alias's check directory after a successful save. With retention 14 it keeps the newest fourteen. A lock rejects overlapping checks for the same alias. Keep manual files outside that directory. A snapshot with a denied probe can still be a valid capture. Review coverage before approving a baseline.

## Optional automation on the workstation

The example units assume this checkout is at `~/Documents/homelab`. Review the paths and alias first. Run the following batch check manually before installing a timer. If it cannot authenticate without prompting, keep using interactive checks until that is resolved.

```sh
python3 audit.py check --host myserver --config private/config.json --batch
```

To schedule a daily run in your user session, use the following commands **only when you want to enable scheduling**.

```sh
mkdir -p ~/.config/systemd/user
cp examples/homelab-audit.service examples/homelab-audit.timer ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now homelab-audit.timer
systemctl --user list-timers homelab-audit.timer
```

The service discards stdout to keep findings out of the journal. Review saved snapshots under `private/history/myserver/` with report, health and diff. Warning and critical findings count as completed runs in systemd. Check operational failures with `systemctl --user status homelab-audit.service`. To stop scheduling, run `systemctl --user disable --now homelab-audit.timer`. Runs depend on the workstation being available and its user manager running.

For optional HTTPS ntfy delivery, store `NTFY_URL=https://notify.example.invalid/private-topic` and optionally `NTFY_TOKEN` in a mode-600 file under `private/ntfy.env`, using your own endpoint. Put each assignment on its own line. Add `EnvironmentFile=%h/Documents/homelab/private/ntfy.env` under `[Service]` in the installed service and append `--notify` to ExecStart. You can append `--prune` or `--baseline private/baselines/myserver-v1.json` independently. Reload the user manager after edits.

Only explicit notification runs with warnings or critical findings send a POST. The body contains aggregate counts across both groups. HTTPS with one topic path is required. Authentication uses a bearer header. Redirects are rejected. A failed notification returns 3 after saving the snapshot. There is no automatic retry. SSH transport failures can notify, while local configuration and data errors go to stderr.

## Security, testing and troubleshooting

Keep snapshots, baselines, endpoint settings and redirected output private. They can reveal addresses, software names and paths. Use `umask 077` in your terminal before redirecting output. The tool creates mode-600 files and publishes each by renaming a completed temporary file on the same filesystem. Store local files in the ignored private directory. Review `git status` and staged changes before publishing. The committed examples should contain only synthetic data.

The alias selects a trusted local SSH configuration. Commands are fixed argument lists. Host-key verification is strict, connection sharing and forwarding are disabled, and the collector never requests sudo. The script runs read-only checks and performs no remediation. An SSH login can generate normal system log entries. Validation detects malformed data but cannot prove a compromised host is reporting truthfully.

```sh
python3 -m unittest discover -s tests -v
python3 -m compileall -q audit.py inventory.py rules.py probe.py tests
python3 -m tabnanny audit.py inventory.py rules.py probe.py tests
sh -n collect.sh
shellcheck -s sh collect.sh
```

ShellCheck is a development tool. CI runs checks on pushes and pull requests. Tests use temporary folders, fake SSH, synthetic system readings and mocked HTTP. They exercise the user-facing commands, policy decisions, malformed inputs, private storage, retention and notification behavior.

| Symptom | What to check |
| --- | --- |
| SSH failure | Run `ssh myserver` directly for the detailed client error. Check the alias, network, host key and login method. The collector limits connection setup to 10 seconds and the whole session to 120 seconds. |
| Unexpected SSH response | Verify Python versions and check whether shell startup files print text during noninteractive SSH sessions. |
| Docker, UFW, journal or SMART unavailable | Review account permissions and available commands. Leave the gap visible if access is intentionally restricted. Docker socket access is highly privileged. |
| DNS unknown or failed | Check that dig is available and the host actually serves DNS on loopback. A local answer alone cannot verify a client's path to Pi-hole. |
| APT list looks stale | The tool uses local metadata. Follow the separate [maintenance procedure](UPDATES.md) when refreshing it is appropriate. |
| Unexpected changes | Compare the original snapshots. DHCP addresses, temporary interfaces, on-demand units, dynamic ports and block-device names may legitimately change. |

This version targets Ubuntu and the documented command formats. UFW visibility does not cover independent nftables policies. A SMART pass is a summary of device health. Reused image tags can hide image-content changes. The collector is sequential, so data can change during a run. A future version could add stable device identifiers without exposing serial numbers, compare image digests and support custom DNS targets. I would measure false positives on real snapshots before adding more rules.

## Probe policy verification, 12 December 2026

The revised policy passed 25 offline tests including simulated disabled collection, optional errors, contradictory settings and maintenance comparisons. Replaying the two existing private snapshots yielded no detected changes in comparable readings. The only health warning was the outstanding reboot. Docker, Compose and UFW were inaccessible. The SMART probe reported a missing utility or system file. The package simulation proposed 20 packages at capture time. Podman was excluded by the revised policy. A fresh collection, privileged firewall review, physical disk assessment and post-maintenance comparison are pending. No server-side changes were made during this replay.
