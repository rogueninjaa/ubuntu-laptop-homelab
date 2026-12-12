# Inventory v1

The [before](../../examples/before.json) and [after](../../examples/after.json) files are complete examples. The executable schema is `SHAPES` plus the validation functions in [inventory.py](../../inventory.py). Every document has exactly five fields.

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

[Home](../../README.md) · [Audit guide](../../AUDIT.md) · [Maintenance](../../UPDATES.md)
