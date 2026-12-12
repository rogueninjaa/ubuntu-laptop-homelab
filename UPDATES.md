# Routine Ubuntu updates on child-titan

Use the [full maintenance procedure](docs/operations/updates.md) in order. Keep a workstation terminal for captures and a separate SSH session for server commands. Avoid changing firewall policy during the same window.

## Before updating

1. [Verify backups, space and services](docs/operations/updates.md#before-updating). Plan for DNS and file sharing interruptions.
2. Investigate disk errors before heavy writes. Use the references below for any unresolved access or storage questions.

### Read-only firewall review on the server

Use the [inspection commands](docs/security/firewall.md#read-only-firewall-review-on-the-server) to distinguish UFW state from the kernel ruleset.

### Proposed UFW policy for a separate maintenance window

Review the [source restrictions and recovery plan](docs/security/firewall.md#proposed-ufw-policy-for-a-separate-maintenance-window) before considering activation.

### Recovered HDD checks on the server

The [SMART procedure](docs/operations/disk-health.md) explains what to check when a utility or permission is missing.

## Review and apply

[Refresh indexes and simulate the upgrade](docs/operations/updates.md#review-and-apply) on the server. Capture the refreshed state on the workstation **before installing packages**. Keep the exact JSON path.

## Verify the result

[Check the transaction, test clients and reboot if requested](docs/operations/updates.md#verify-the-result). Compare the new capture with the saved path. A pending reboot in both captures still deserves attention.

[Home](README.md) · [Command reference](AUDIT.md) · [First live audit](docs/case-studies/first-live-audit.md)
