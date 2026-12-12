# Configuration and findings

From the workstation checkout, create the private copy once. Review and edit it before the last command, which contacts the server.

```sh
mkdir -p -m 700 private
cp -n examples/config.json private/config.json
chmod 600 private/config.json
python3 audit.py check --host myserver --config private/config.json
```

Edit the copy under `hosts`. Alias names are exact. The CLI reads `private/config.json` automatically when present. An explicit `--config` replaces that file for the command. For myserver I expect SSH, Pi-hole, Samba and Tailscale to run. I have no Docker workloads and have not intentionally configured a host firewall. Missing Docker or UFW readings are informational for this setup. Add only containers you expect to stay up. Unlisted aliases use built-in defaults. Unknown settings and misspelled severity codes are errors.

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

Required means missing evidence triggers a warning. By default this covers SSH, local DNS, systemd services, filesystems, memory and reboot status. Configuring expected containers also requires Docker. SSH transport is mandatory. The personal policy additionally requires kernel and APT readings for maintenance. Other probes default to optional. A confirmed SMART failure is critical even when collecting SMART is optional. Disabled probes skip their own collection and are ignored in health and diff under that policy. Related probes may use the same tools. Disable Compose separately from Docker. SMART also needs disk discovery. Use `"probes": {"podman": "disabled"}` to skip Podman. For this laptop the private policy covers both SSH aliases. The [public example](../../examples/config.json) shows the LAN alias. To use the same checks away from home, copy that host entry under `myserver-ts` in your private file.

The parser rejects contradictory settings. You cannot disable SSH, make services optional while listing expected units, or make Docker optional while expecting containers. With `dns` set to false, omit the DNS mode or mark it disabled. Health applies required/optional policy to missing data. Diff labels missing comparisons `coverage_gap` regardless of that distinction.

The maintenance diff reports changed APT package-name sets and reboot flag transitions. A changed proposal can also reflect refreshed package indexes. Verify actual installation in the APT transaction history. See the [maintenance procedure](../../UPDATES.md) for the firewall review, disk checks and reboot sequence.

## Detection rules

Default codes are grouped by severity below. Rules for missed readings apply independently of healthy values.

| Level | Finding codes |
| --- | --- |
| info | updates_changed, reboot_changed, first_run, coverage_gap, port_closed, service_added, service_started, service_recovered, container_added, interface_changed, mount_changed, os_changed, kernel_changed, hardware_changed |
| warning | port_opened, service_removed, service_stopped, container_removed, container_changed, disk_growth, firewall_changed, disk_high, memory_low, reboot_pending, probe_error, expected_unknown |
| critical | service_failed, expected_service, expected_container, dns_failed, ssh_failed, firewall_disabled, disk_full, smart_failed |

Diff compares listener sets by protocol, address and port, independent of process visibility. Installed units and running/failed transitions are separate. Containers are keyed by engine and name. It compares image references, state and port mappings, ignoring elapsed time in display status. Interfaces use name, addresses, state and speed. Hardware comparisons cover CPU, architecture, model, firmware memory details and block device layout. A change from active to inactive UFW is critical. CPU samples, memory usage, clock time, load and timers are excluded from change detection.

Health flags all failed units and checks that expected units and containers are running. It also evaluates disk, available memory, reboot, DNS, SSH and SMART results. Inaccessible required readings produce a warning. Other unavailable readings produce an informational gap. Errors in optional probes are informational. Required probe errors produce warnings. The same incident can appear in both health and changes.

[Home](../../README.md) · [Audit guide](../../AUDIT.md) · [Maintenance](../../UPDATES.md)
