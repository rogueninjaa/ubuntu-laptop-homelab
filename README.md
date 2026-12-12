# My Ubuntu homelab

I built a read-only audit tool to answer two questions about this server. What changed since the last inventory, and which services need attention right now? It collects a snapshot over SSH, checks it against per-host settings, and produces Markdown or JSON. The examples run offline with Python 3.10+.

```sh
python3 audit.py diff examples/before.json examples/after.json
python3 audit.py health examples/after.json --config examples/config.json
```

Both examples intentionally return exit code 2. The fictional server has a failed service. See the [audit guide](AUDIT.md) for a walkthrough, architecture, JSON schema, rules, testing, and optional scheduling. The [update checklist](UPDATES.md) covers routine maintenance.

## The lab

I turned an old laptop into an Ubuntu server to filter DNS requests with Pi-hole and share files over my home network with Samba. I manage the server, `child-titan`, over SSH from my laptop.

## Building the server

I replaced the laptop’s hard drive with an HDD from another used laptop and set up Ubuntu on it. I keep the server near the air conditioner in the living room, where I can plug it directly into the ISP router.

| Component | My setup |
| --- | --- |
| Laptop family | HP Laptop 15-da0xxx |
| Operating system | Ubuntu 26.04.1 LTS |
| CPU | Intel Celeron N4000 with 2 cores and 2 threads. Base frequency is 1.10 GHz, with burst speeds up to 2.60 GHz. [Intel processor specifications](https://www.intel.com/content/www/us/en/products/sku/128988/intel-celeron-processor-n4000-4m-cache-up-to-2-60-ghz/specifications.html) |
| Installed RAM | One 4 GB DDR4 module, rated and configured at 2400 MT/s. Ubuntu reported 3.3 GiB usable. |
| RAM upgrade | HP specifies one physical memory slot and an 8 GB maximum for the Celeron version. To reach 8 GB, replace the existing module with one 8 GB DDR4-2400 laptop SO-DIMM. The firmware also lists an empty slot, which conflicts with HP’s board specification. [HP service guide, Memory](https://kaas.hpcloud.hp.com/pdf-public/pdf_12438675_en-US-1.pdf#page=12) |
| Storage | 232.9 GiB HDD with an ext4 root filesystem |
| Docker | The engine was running during the audit. I don’t currently run any applications in Docker. |
| Host firewall | I haven’t configured a host firewall. The collector lacked permission to verify UFW’s state. |

## Upgrade plans

As of 5 December 2026, I plan to buy an SSD that I can later reuse in another server and defer the RAM upgrade. I want a more capable computer for my main server as my experiments grow, with space for high-capacity 3.5-inch hard drives. Once I have that machine, I plan to keep this laptop as an additional node. Its future role is still to be decided.

My home internet connection is about 100 Mbit/s down and 20 Mbit/s up. For uploads from university to my home server, the relevant limits are cellular upload speed and my home's download speed. I have observed cellular speeds around 50 Mbit/s at university, though the upload rate needs to be confirmed separately. At a sustained 50 Mbit/s upload rate, the theoretical transfer ceiling would be 6.25 MB/s before overhead.

## Network layout

A single Ethernet cable runs from the living room to my room. An unmanaged switch there connects my laptop and a second router that I repurposed as a Wi-Fi access point.

```text
ISP router (living room)
├── Ubuntu server (child-titan, local DNS via Pi-hole)
└── Ethernet to my room
    └── 100 Mbps unmanaged switch
        ├── Laptop
        └── Wi-Fi access point
```

## DNS filtering with Pi-hole

At first I let the router assign the server’s address. It kept the same IP even after I restarted the router or moved the cable to a different port. Once I started using the server for DNS, I used the router’s admin dashboard to give it a fixed LAN address. That way, each device can keep pointing to the same DNS server.

I manually changed the DNS setting on each device in my home to use Pi-hole. When a device looks up an advertising domain on a blocklist, Pi-hole blocks that lookup. I use Pi-hole’s web interface to monitor DNS activity and see which requests it blocks. On the Ubuntu host, Pi-hole’s DNS service runs as `pihole-FTL.service`.

Pi-hole forwards queries that need upstream resolution to Quad9. Its primary DNS address is `9.9.9.9` and its secondary DNS address is `149.112.112.112`. I chose Quad9 because it blocks known malicious domains, including those used for phishing or distributing malware. This adds upstream protection alongside Pi-hole’s local ad blocking. [Quad9 DNS services](https://quad9.net/service/service-addresses-and-features/)

Quad9 validates DNSSEC signatures for signed domains and does not retain end-user IP addresses in its DNS query logs. [Quad9 privacy policy](https://quad9.net/privacy/policy/)

### Adult-content filtering

On `child-titan`, Pi-hole uses [Steven Black’s pornography-only list](https://raw.githubusercontent.com/StevenBlack/hosts/master/alternates/porn-only/hosts) alongside its existing blocklist. It covers devices that use Pi-hole for DNS. To restore it, add the linked URL under **Lists** as a blocklist, assign it to the client groups to filter, and run **Tools → Update Gravity**.

From a client, run `dig +short pornhub.com A` and `dig +short example.org A`. On this setup the blocked domain returns `0.0.0.0` and the ordinary domain returns public addresses. To undo the change, disable the pornography-only list and update gravity again.

## Shared storage with Samba

I set up a Samba share called `games` for games I come back to during the holidays or summer. With a 100 Mbps internet connection, downloading a large game a second time can take hours. Keeping a copy on the server lets me free up space on my laptop between sessions and copy the files back over the LAN when I want to play again.

I open the share in my laptop’s file manager and copy files between the server and my local folders. These transfers go through the 100 Mbps switch in my room. My next hardware upgrade is a gigabit unmanaged switch so that this part of the network can carry larger file transfers at higher speeds.

### Opening the games share away from home

With the server online and my laptop connected to Tailscale, I can use the **Games (Tailscale)** bookmark in Ubuntu Files. To enter the address manually, I open Files, press **Ctrl+L**, enter `smb://SERVER_TAILSCALE_IP/games`, and press **Enter**. I substitute the server’s address from Tailscale for `SERVER_TAILSCALE_IP`. If prompted, I use the same Samba login I use at home.

To verify remote uploads, connect the laptop to a phone hotspot using mobile data, open the share, and copy a small file into it. Reopen the file from the share to verify the transfer. This off-site test is pending.

## How I connect

I keep two SSH aliases on my laptop. Both connect to the same Ubuntu server.

| Where I’m connecting from | Command | Connection |
| --- | --- | --- |
| At home | `ssh myserver` | Connects directly to the server’s LAN address |
| Away from home | `ssh myserver-ts` | Connects to the server’s Tailscale address over my private Tailscale network |

## How I inventory the lab

On my laptop I run `sh ~/Documents/homelab/collect.sh` to save a dated inventory over SSH. The [script](collect.sh) reads the laptop model, processor, and firmware-reported memory module details alongside disk usage, network interfaces, listening ports, systemd services, and scheduled timers. I keep the snapshots locally so I can compare them after a change.
