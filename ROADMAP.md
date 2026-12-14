# Learning roadmap

These phases describe what I want to learn and the evidence I would use to verify it. Later experiments depend on time and hardware.

## 1. Infrastructure foundation

**In use.** Ubuntu Server, Pi-hole with Quad9, Samba, SSH and Tailscale. [Network notes](docs/networking.md) include a pending mobile-data upload test. I plan to replace the 100 Mbit/s switch and eventually reuse the laptop as a second node.

**Manual test.** On mobile data with home Wi-Fi disconnected, open the [Tailscale bookmark](docs/networking.md#opening-the-games-share-away-from-home). Upload a small disposable file, reopen it and compare its checksum to the original. Record which route was used. Verify the local bookmark again at home.

## 2. Infrastructure auditing

**Implemented.** Structured JSON, Markdown regeneration, health rules, change detection, rolling history, approved baseline comparison, offline tests and a GitHub Actions workflow.

**Partially verified.** [Two live snapshots](docs/case-studies/first-live-audit.md) demonstrated a persistent warning. The revised policy was replayed offline. I still need a fresh capture with that policy and a known change to compare.

**Practice.** Run the [offline tour](docs/audit/quickstart.md#five-minute-offline-tour) and explain why health and diff can disagree. Take two captures under one alias and policy around an already planned change, such as a kernel update. Record the expected change before looking at the diff. Review gaps, then [approve a baseline](docs/audit/automation.md#approved-baselines-and-cleanup) only after explaining the results.

## 3. Security and reliability

**Next session.** Start with the [manual monitoring guide](docs/operations/monitoring.md). Each box needs its own evidence. A passing offline test covers the code only.

- [ ] [Disk health](docs/operations/monitoring.md#1-establish-disk-health). Obtain the first usable HDD reading. Record any difference between the admin check and the audit account.
- [ ] [Backup and recovery](docs/operations/monitoring.md#2-prove-a-backup-can-be-restored). Compare a restored file byte for byte and rehearse recovering a real configuration.
- [ ] [Restricted SSH](docs/operations/monitoring.md#3-give-the-scheduled-audit-a-restricted-login). Verify an unattended capture and confirm the identity cannot open an ordinary shell.
- [ ] [SMART extensions](docs/operations/disk-health.md#extend-the-audit). Add dated sector counters, handle stale data and test with synthetic failures.
- [ ] [Daily checks](docs/audit/automation.md#optional-automation-on-the-workstation). Verify a new JSON file after a scheduled run, including after a fresh login.
- [ ] [Phone alerts](docs/audit/automation.md#test-ntfy-delivery). Deliver a test warning, verify a real rule using a temporary policy and restore normal settings.
- [ ] [Uptime Kuma](docs/operations/monitoring.md#7-add-uptime-kuma). Test detection and recovery with a disposable endpoint. Record the monitoring host's blind spots.

**Maintenance.** The [interactive update helper](UPDATES.md) exists. During the next necessary update, record a before snapshot, review the package proposal and compare after reboot if one is requested. Confirm client DNS and a file read from Samba. Keep the [host firewall rehearsal](docs/security/firewall.md) separate, with local console recovery and a second SSH session available.

## 4. Infrastructure engineering

Work through one experiment at a time. Keep a short before-and-after record for each.

| Project | First experiment | Evidence before moving on |
| --- | --- | --- |
| Gigabit switch | On the same wired client, record negotiated speeds and three network-only transfers in each direction. Repeat after swapping only the switch. | Compare median Mbit/s with sustained Samba MB/s on one large file. Divide Mbit/s by eight for a theoretical ceiling. Check the copied file's hash. |
| SSD migration | Verify recovery first. Record the [HDD baseline](docs/hardware.md#hdd-read-speed), services and mounts. Rehearse booting the replacement with the old drive disconnected. | DNS, SSH and Samba survive reboot. The original drive remains untouched until recovery is proven. |
| Ansible | Build an inventory with one disposable VM. Install one package, manage a test configuration and restart the test service only on change. | First run converges, second run reports zero changes, and a deliberate edit is repaired. |
| Forgejo | Host a private test repo on a disposable machine. Clone, push a branch and merge it. Back up configuration, repositories and database consistently. | Restore to a clean instance and clone the same commit. |
| CI/CD | Run the offline audit tests on a practice repo. Gate deployment of a harmless sample page on a passing build. Keep production credentials out of the runner. | A broken test blocks deployment. A corrected commit deploys, and the previous version can be restored. |
| Prometheus and Grafana | Collect CPU, available memory and filesystem usage from one test node. Restrict access to the lab and start with short retention. | Compare a panel with a simultaneous terminal reading. Stop the test exporter and distinguish missing data from zero usage. Record storage and RAM costs. |

## 5. Embedded systems integration

**Planned.** Start with a synthetic temperature reading from one ESP32 and a local MQTT broker. Give the board permission to publish only its own topic. Use a separate read-only subscriber and verify the broker certificate. Keep Wi-Fi credentials and device keys outside the repository.

1. Publish a timestamp, sequence number, value and unit once a minute. Confirm the subscriber sees increasing sequence numbers.
2. Test a denied publish to a different test topic. Verify an untrusted certificate prevents connection.
3. Disconnect the test board for three reporting intervals. Expect a stale-reading warning, then recovery on reconnect. Check that retained old data cannot look fresh.
4. Chart one day of measurements and check gaps and duplicates before adding a second sensor.

[Home](README.md) · [Project history](CHANGELOG.md)
