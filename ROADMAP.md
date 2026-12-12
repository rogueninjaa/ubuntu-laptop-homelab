# Learning roadmap

These phases describe what I want to learn and the evidence I would use to verify it. Later experiments depend on time and hardware.

## 1. Infrastructure foundation

**In use.** Ubuntu Server, Pi-hole with Quad9, Samba, SSH and Tailscale. [Network notes](docs/networking.md) include a pending mobile-data upload test. I plan to replace the 100 Mbit/s switch and eventually reuse the laptop as a second node.

## 2. Infrastructure auditing

**Implemented.** Structured JSON, Markdown regeneration, health rules, change detection, rolling history, approved baseline comparison, offline tests and a GitHub Actions workflow.

**Partially verified.** [Two live snapshots](docs/case-studies/first-live-audit.md) demonstrated a persistent warning. The revised policy was replayed offline. I still need a fresh capture with that policy and a known change to compare.

## 3. Security and reliability

**Implemented but unverified in deployment.** SMART probe, systemd user timer and ntfy integration. Verify a disk reading with limited privileges, a scheduled capture and delivery of a controlled alert.

**Planned.** Restore a backup to a separate location, compare files, then record an upgrade and reboot against a pre-maintenance snapshot. Inspect existing packet filtering before testing the [host firewall proposal](docs/security/firewall.md) with console recovery available.

## 4. Infrastructure engineering

**Planned.** Benchmark network throughput independently of storage, then measure Samba transfers. Reproduce a service on a test host with Ansible. Try hosting Forgejo and building a CI/CD pipeline for a disposable deployment. Evaluate Prometheus and Grafana for trends and measure their resource use.

## 5. Embedded systems integration

**Planned.** Send ESP32 telemetry through MQTT. Test device authentication, topic permissions and TLS certificate validation. Monitor missing readings and reconnects before adding more IoT devices.

[Home](README.md) · [Project history](CHANGELOG.md)
