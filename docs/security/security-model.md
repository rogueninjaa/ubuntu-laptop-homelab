# Security model

## Implemented controls

Keep snapshots, baselines, endpoint settings and redirected output private. They can reveal addresses, software names and paths. Use `umask 077` in your terminal before redirecting output. The tool creates mode-600 files and publishes each by renaming a completed temporary file on the same filesystem. Store local files in the ignored private directory. Review `git status` and staged changes before publishing. The committed examples should contain only synthetic data.

The alias selects a trusted local SSH configuration. Commands are fixed argument lists. Host-key verification is strict, connection sharing and forwarding are disabled, and the collector never requests sudo. The script runs read-only checks and performs no remediation. An SSH login can generate normal system log entries. Validation detects malformed data but cannot prove a compromised host is reporting truthfully.

Treat the SSH alias and local SSH settings as trusted inputs. Verify the fingerprint independently before first use. Strict host checking prevents silently trusting a replacement server. Disabling agent forwarding keeps the server from using the workstation’s agent. Isolated Python limits interference from user modules. These controls still rely on a trustworthy SSH client, host and remote executables.

The collector counts selected SSH failures without storing journal lines. It hashes UFW status but inventory files still contain listeners, addresses, mount points and potentially Compose paths. File modes limit local access. They provide no encryption or signature. Ignore rules do not protect tracked files or forced additions. Review `git diff --cached` and keep redirected Markdown under `private/`. Notifications transmit counts, and the endpoint and delivery timing still deserve protection.

## Deployment and unknowns

| Observation | What I can conclude |
| --- | --- |
| Docker engine running, no applications in my setup | Workload details were denied. I kept Docker and Compose optional without granting socket access. Podman is unused and disabled in my policy. |
| No intentional host firewall setup | UFW denied access. Kernel filtering and actual reachability remain unknown. The [firewall plan](firewall.md) is proposed. |
| Recovered drive | [SMART](../operations/disk-health.md) remains unverified. A backup restore drill is pending. |
| Scheduled checks and notifications | [Opt-in examples](../audit/automation.md) exist. No verified continuous monitoring or delivery. |

I review findings before changing the system. A false positive should never trigger a firewall change, package upgrade or reboot. See the [first audit](../case-studies/first-live-audit.md) for what was observed.

[Home](../../README.md) · [Audit guide](../../AUDIT.md) · [Maintenance](../../UPDATES.md)
