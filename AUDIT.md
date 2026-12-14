# Auditing a small Ubuntu server

I started with a shell script to collect evidence for my notes. Today I use `health` to ask what needs attention and `diff` to ask what changed. A service that failed yesterday and is still down today can produce a critical health finding and a quiet comparison.

[Manual monitoring projects](docs/operations/monitoring.md) · [Deployment checklist](ROADMAP.md#3-security-and-reliability)

## Five-minute offline tour

Start with the [synthetic walkthrough](docs/audit/quickstart.md). No server or credentials are needed.

## Command reference

Run these from the **workstation** checkout. Commands using `myserver` require the corresponding trusted SSH alias. Replace uppercase paths with reviewed filenames. Keep redirected output private.

| Task | Command |
| --- | --- |
| Connect from home or away | `ssh myserver` or `ssh myserver-ts` |
| Collect Markdown with the default alias | `./collect.sh` |
| Collect JSON or both formats | `./collect.sh myserver --format json` or `./collect.sh myserver --format both` |
| Regenerate Markdown to stdout | `python3 audit.py report FIRST.json` |
| Check saved health as JSON | `python3 audit.py health FIRST.json --json` |
| Compare snapshots | `python3 audit.py diff FIRST.json SECOND.json` (append `--json` for JSON) |
| Collect and compare to rolling history | `python3 audit.py check --host myserver` |
| Compare a fresh capture to an approved copy | `python3 audit.py check --host myserver --baseline private/baselines/myserver-v1.json` |
| Test offline | `python3 -m unittest discover -s tests -v` |
| Inspect optional user timer | `systemctl --user list-timers --all homelab-audit.timer` |

On the **server** after login, start with `systemctl --failed`, `df -h / /boot` and `uname -r`. Follow the [maintenance checklist](UPDATES.md) for updates and reboot.

## How it works

- [Architecture and design choices](docs/audit/architecture.md)
- [Security and trust boundaries](docs/security/security-model.md)

## First live run

[Prerequisites and collection](docs/audit/quickstart.md#first-live-run) cover fingerprints, aliases and file locations.

## First field test

[Live results and offline policy replay](docs/case-studies/first-live-audit.md) explain how the same reboot request appeared twice.

## Interpreting results

[Outputs and exit codes](docs/audit/quickstart.md#interpreting-results) distinguish critical findings from collection failures.

## Inventory v1

[Schema and units](docs/audit/inventory-schema.md) describe how to interpret empty, unavailable, erroneous and disabled readings.

## Configuration and findings

[Host policy and detection rules](docs/audit/configuration.md) list thresholds, probe requirements and severity overrides.

## Approved baselines and cleanup

[Baseline approval and retention](docs/audit/automation.md#approved-baselines-and-cleanup) explain which snapshots can be pruned.

## Optional automation on the workstation

[User timer and ntfy setup](docs/audit/automation.md#optional-automation-on-the-workstation) require explicit setup.

## Security, testing and troubleshooting

[Offline tests and diagnosis](docs/audit/quickstart.md#offline-tests-and-troubleshooting) · [Security model](docs/security/security-model.md)

## Probe policy verification, 12 December 2026

[Offline policy results](docs/case-studies/first-live-audit.md#offline-policy-verification-on-12-december-2026) cover replay of saved data.

[Home](README.md)
