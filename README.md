# Ubuntu Laptop Homelab

## Overview

I turned an old HP laptop into `child-titan`, my home DNS and file server. It filters DNS requests for devices at home and gives me somewhere to keep large games between semesters. I can free up space on my workstation without downloading everything again.

I also use the lab to learn Linux administration, networking and security. When I need a better way to manage the server, I write software to automate the work. This repository is my maintenance reference and a portfolio of the engineering projects I’m building as I prepare for a summer internship.

## Current services

| Technology | Purpose | Deployment status |
| --- | --- | --- |
| Pi-hole | Filter DNS requests and review blocked domains | Active on the server |
| Quad9 | Resolve upstream DNS queries and block known malicious domains | In use as an external resolver |
| Samba | Share files through the `games` folder in Ubuntu Files | Active on the LAN |
| Tailscale | Reach the server privately when I’m away from home | In use for remote access |
| OpenSSH | Administer Ubuntu over the LAN or Tailscale | Active on the server |
| Docker | Container runtime for experiments | Installed, no application workloads |
| Custom audit tool | Inventory the server and check for changes | Run on demand from the workstation over SSH |

## Hardware specifications

| Component | Configuration |
| --- | --- |
| Laptop | HP Laptop 15-da0xxx |
| Hostname | `child-titan` |
| Operating system | Ubuntu Server 26.04.1 LTS at the first live audit |
| CPU | Intel Celeron N4000, 2 cores and 2 threads |
| Memory | One 4 GB DDR4 module at 2400 MT/s |
| Storage | Recovered 232.9 GiB HDD, ext4 root filesystem |
| Ethernet | 1 Gbit/s negotiated with the ISP router |

The Celeron model has a single memory slot according to HP, despite the firmware listing a spare. [Hardware notes and upgrade options](docs/hardware.md) explain why I’m prioritizing storage.

## Network

Solid lines show physical links. Dotted arrows show how services communicate. The remote workstation is the same machine away from home.

```mermaid
flowchart TB
    subgraph server["child-titan · Ubuntu Server"]
        dns["Pi-hole"]
        ssh["OpenSSH"]
        smb["Samba"]
    end
    router["ISP router"] ---|"1 Gbit/s negotiated"| server
    router --- sw["100 Mbit/s unmanaged switch"]
    sw --- pc["Main workstation · audit CLI"]
    sw --- ap["Repurposed router · Wi-Fi access point"]
    ap ---|Wi-Fi| clients["Home clients"]
    clients -. DNS .-> dns
    dns -. upstream .-> quad["Quad9"]
    pc -. admin and audit .-> ssh
    pc -. files .-> smb
    away["Remote workstation"] -. Tailscale .-> ssh
    away -. Tailscale upload test pending .-> smb
```

The server negotiated a gigabit link with the router. The **100 Mbit/s switch** in my room caps wired transfers at 12.5 MB/s before overhead. The [HDD averaged about 89 MB/s in sequential reads](docs/hardware.md#hdd-read-speed), so replacing the switch should speed up large downloads from the Samba share.

## Engineering projects

### Linux server deployment

I fitted a drive recovered from another laptop, installed Ubuntu Server and connected it directly to the router. I wrote a [maintenance checklist](UPDATES.md) around the services my household depends on, including how to check failed systemd units and test DNS and file access after a reboot.

### DNS filtering and shared storage

I reserved a LAN address for the server and configured each home device to use Pi-hole. I verified filtering by comparing a blocked domain with an ordinary lookup. For file sharing, I configured Samba so I can move games between the server and my workstation using the file manager. [Network setup and verification](docs/networking.md)

### Remote administration

I use two SSH aliases for the same server, one for the LAN and one for Tailscale. I also set up a Tailscale bookmark for the Samba share. I still need to [verify an upload over mobile data](docs/networking.md#opening-the-games-share-away-from-home).

### Infrastructure auditing

[![Offline audit checks](https://github.com/rogueninjaa/ubuntu-laptop-homelab/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/rogueninjaa/ubuntu-laptop-homelab/actions/workflows/ci.yml)

I built a command-line tool using POSIX shell and the Python standard library. It runs read-only probes over SSH without a permanent server agent. I keep validated JSON snapshots private, regenerate Markdown reports and compare services, listeners and storage against the previous run or an approved baseline.

**First live audit, 12 December 2026.** Of 27 probes, 22 returned data, five were unavailable and none reported an error. The regenerated Markdown matched byte for byte. Two snapshots showed no drift in comparable readings, yet both flagged a pending reboot. That’s why I evaluate health separately from changes.

The CI badge covers the audit tool’s offline checks. All 25 tests passed during policy verification.

**Try it offline** from the repository root on Linux with Python 3.10+. Run each command separately.

```sh
python3 audit.py diff examples/before.json examples/after.json --config examples/config.json
python3 audit.py health examples/after.json --config examples/config.json
```

The fictional server gains a TCP listener on port 8080, its root filesystem usage rises from 60% to 85%, and `demo.service` fails. Both commands exit **2** for a critical finding. [Walk through the output](docs/audit/quickstart.md).

[Audit guide](AUDIT.md) · [First live audit case study](docs/case-studies/first-live-audit.md)

## Current limitations

- Two cores and 4 GB of RAM limit concurrent experiments. The 100 Mbit/s switch limits wired transfers.
- I haven’t verified SMART health on the recovered HDD or completed a backup restore drill.
- I haven’t intentionally configured a host firewall. The audit account couldn’t read UFW status, so the effective policy remains unknown.
- Snapshots can miss short outages. The timer and notification examples still need deployment testing.

## Roadmap

Next I want to test backup restoration, inspect the disk and firewall, and benchmark transfers before replacing the switch. Later experiments include Ansible, Forgejo, Prometheus and Grafana, and ESP32 telemetry over MQTT. [Full learning roadmap](ROADMAP.md) · [Manual monitoring projects](docs/operations/monitoring.md)

## Documentation

| Goal | Guide |
| --- | --- |
| Reproduce the setup | [Hardware history](docs/hardware.md) · [Networking, DNS and Samba](docs/networking.md) |
| Maintain the server | [Update checklist](UPDATES.md) · [Disk health](docs/operations/disk-health.md) |
| Review security | [Security model](docs/security/security-model.md) · [Firewall proposal](docs/security/firewall.md) |
| Run or explain the tool | [Command reference](AUDIT.md) · [Architecture and trade-offs](docs/audit/architecture.md) · [Rules](docs/audit/configuration.md) |
| Follow the project | [Changelog](CHANGELOG.md) · [Roadmap](ROADMAP.md) |
