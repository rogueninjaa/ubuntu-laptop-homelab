# Ubuntu laptop homelab and SSH infrastructure audit

[![Offline audit checks](https://github.com/rogueninjaa/ubuntu-laptop-homelab/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/rogueninjaa/ubuntu-laptop-homelab/actions/workflows/ci.yml)

I turned an old HP laptop into a DNS and file server. When I started documenting it, I couldn’t remember every change I’d made. I built a small tool to answer two questions before and after maintenance. **What changed? What still needs attention?**

- A POSIX shell launcher and Python standard library CLI collect hardware, storage, services, listeners and update information over SSH.
- Validated JSON snapshots produce Markdown reports. I can compare against the last run or an approved baseline and check health against per-host rules.
- I run the analysis on my workstation. The two-core server needs no permanent audit agent. Synthetic fixtures let me test failures without interrupting DNS at home.

## Try it offline

From the checkout on Linux with Python 3.10+, run each command separately.

```sh
python3 audit.py diff examples/before.json examples/after.json --config examples/config.json
python3 audit.py health examples/after.json --config examples/config.json
```

The fictional server gains a TCP listener on port 8080, its root filesystem grows from 60% to 85%, and `demo.service` fails. Both commands exit **2** for a critical finding. [Walk through the output](docs/audit/quickstart.md).

## Network

Solid lines show physical links. Dotted arrows show selected application paths. The Tailscale path represents my workstation away from home.

```mermaid
flowchart TB
    subgraph server["child-titan · Ubuntu Server"]
        dns["Pi-hole"]
        ssh["SSH"]
        smb["Samba"]
    end
    router["ISP router"] ---|"1 Gbit/s negotiated"| server
    router --- sw["100 Mbit/s unmanaged switch"]
    sw --- pc["Main workstation · audit CLI"]
    sw --- ap["Repurposed router · Wi-Fi access point"]
    ap ---|Wi-Fi| clients["Home clients"]
    clients -. DNS .-> dns
    dns -. upstream .-> quad["Quad9"]
    pc -. audit .-> ssh
    pc -. files .-> smb
    away["Remote workstation"] -. Tailscale .-> ssh
    away -. Tailscale .-> smb
```

**HP Laptop 15-da0xxx** · Celeron N4000 (2 cores) · 4 GB DDR4-2400 · recovered 232.9 GiB HDD · Ubuntu 26.04.1 LTS at capture. The gigabit server link is a negotiated rate. Wired workstation transfers still cross the slower switch.

## Verified results and limits

On 12 December 2026, **22 of 27** live probes returned data, five were unavailable and none reported an error. I reproduced the Markdown from JSON exactly. A second snapshot showed no drift in comparable readings, while health still warned about a pending reboot. **25 offline tests passed** during policy verification. [Read the case study](docs/case-studies/first-live-audit.md).

UFW state and SMART health remain unknown. Docker is installed without application workloads. Snapshots can miss short outages. My next steps are a backup restore drill, a disk check and a measured maintenance window.

## Documentation

| Goal | Guide |
| --- | --- |
| Run or explain the tool | [Command reference](AUDIT.md) · [Architecture and trade-offs](docs/audit/architecture.md) · [Rules](docs/audit/configuration.md) |
| Reproduce the setup | [Hardware history](docs/hardware.md) · [Networking, DNS and Samba](docs/networking.md) |
| Maintain the server | [Update checklist](UPDATES.md) · [Security model](docs/security/security-model.md) · [Firewall proposal](docs/security/firewall.md) |
| Follow the project | [Changelog](CHANGELOG.md) · [Roadmap](ROADMAP.md) |
