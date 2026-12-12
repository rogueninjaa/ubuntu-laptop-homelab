# First live audit of child-titan

## Problem and objective

I rely on this laptop for DNS and file sharing. If a service is down after maintenance, was it already down before I started? My first experiment was deliberately quiet. I wanted to reproduce one report, compare two captures and retain an outstanding warning without inventing a change.

## Constraints and implementation

With two Celeron cores, 4 GB of RAM and a recovered HDD, I kept history and analysis on my workstation. An ordinary SSH account runs the [read-only probe](../audit/architecture.md). Each result records whether the measurement succeeded. An unreadable list cannot make every entry look deleted.

## Live test on 12 December 2026

I collected Markdown and JSON together from Ubuntu 26.04.1 LTS. The JSON passed schema validation. Regenerating the Markdown from that JSON produced a byte-for-byte match.

I seeded the rolling history with the first JSON and ran `check` to capture and compare again. The timestamps were 3 minutes 25 seconds apart. I made no intentional changes between runs.

| Evidence from the two private snapshots | Result |
| --- | --- |
| Probe outcomes in each capture | 27 attempted, 22 successful, 5 unavailable, 0 probe errors |
| Services and DNS | SSH, Pi-hole, Samba and Tailscale running. No failed systemd units. Local DNS check passed. |
| Storage and updates | Root filesystem 42% used. Cached APT simulation proposed 20 packages. Reboot requested both times. |
| Automated comparison | No changes in comparable data. Docker, Podman and UFW comparisons lacked readings. |
| Health | Reboot warning persisted. No new reboot transition. |

### Why five unavailable readings mattered

Docker and Compose denied access even though systemd showed the engine running. I have no application workloads there. UFW also denied access. A missing command or system file prevented readings for Podman and SMART. Those outcomes describe what the account could observe. They cannot establish an empty container list, inactive firewall or healthy drive.

Compose and SMART do not have direct drift rules. That explains why five missing measurements produced three comparison gaps.

## Offline policy verification on 12 December 2026

I disabled unused Podman in the policy and left Docker, Compose, UFW and SMART optional. Kernel and APT evidence are required for maintenance. Replaying the **same two files** produced two informational comparison gaps and no other changes. Health showed four informational gaps and one warning for the reboot. The stored files still contain the original 27 outcomes.

The 25 offline tests passed, including simulated disabled collection, optional errors, contradictory settings and maintenance transitions. The [GitHub Actions push run](https://github.com/rogueninjaa/ubuntu-laptop-homelab/actions/runs/49023186626) for commit `a094173` also succeeded. That workflow tests the code offline. [Repeat the synthetic tests](../audit/quickstart.md#offline-tests-and-troubleshooting). The public fixtures exercise deliberately different scenarios. The private captures are excluded from Git.

## Lessons and next experiment

Separating health from drift made a quiet comparison useful. I could see that the reboot request persisted. The package count is a proposal based on cached indexes, so I cannot infer which packages were installed. A loopback DNS response leaves the client path untested.

The next experiment is a [maintenance window](../operations/updates.md) with the revised policy, transaction logs and before/after snapshots. I still need a privileged [firewall review](../security/firewall.md), a [physical disk assessment](../operations/disk-health.md) and a verified backup restore. This test establishes neither continuous uptime nor successful scheduled delivery.

[Home](../../README.md) · [Audit guide](../../AUDIT.md)
