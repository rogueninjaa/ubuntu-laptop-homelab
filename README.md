# My Ubuntu homelab

I turned an old laptop into an Ubuntu server to filter DNS requests with Pi-hole and share files over my home network with Samba. I manage the server, `child-titan`, over SSH from my laptop.

## Building the server

I replaced the laptop’s hard drive with an HDD from another used laptop and set up Ubuntu on it. I keep the server near the air conditioner in the living room, where I can plug it directly into the ISP router.

| Component | My setup |
| --- | --- |
| Operating system | Ubuntu 26.04.1 LTS |
| CPU and memory | 2 logical CPUs and 3.3 GiB of RAM |
| Storage | 232.9 GiB HDD with an ext4 root filesystem |
| Container runtime | Docker Engine |

## Network layout

A single Ethernet cable runs from the living room to my room. An unmanaged switch there connects my laptop and a second router that I repurposed as a Wi-Fi access point.

```text
ISP router (living room)
├── Ubuntu server (child-titan)
└── Ethernet to my room
    └── 100 Mbps unmanaged switch
        ├── Laptop
        └── Wi-Fi access point
```

## DNS filtering with Pi-hole

At first I let the router assign the server’s address. It kept the same IP even after I restarted the router or moved the cable to a different port. Once I started using the server for DNS, I used the router’s admin dashboard to give it a fixed LAN address. That way, each device can keep pointing to the same DNS server.

I manually changed the DNS setting on each device in my home to use Pi-hole. When a device looks up an advertising domain on a blocklist, Pi-hole blocks that lookup. I use Pi-hole’s web interface to monitor DNS activity and see which requests it blocks. On the Ubuntu host, Pi-hole’s DNS service runs as `pihole-FTL.service`.

## Shared storage with Samba

I set up a Samba share called `games` for games I come back to during the holidays or summer. With a 100 Mbps internet connection, downloading a large game a second time can take hours. Keeping a copy on the server lets me free up space on my laptop between sessions and copy the files back over the LAN when I want to play again.

I open the share in my laptop’s file manager and copy files between the server and my local folders. These transfers go through the 100 Mbps switch in my room. My next hardware upgrade is a gigabit unmanaged switch so that this part of the network can carry larger file transfers at higher speeds.

## How I connect

I keep two SSH aliases on my laptop. Both connect to the same Ubuntu server.

| Where I’m connecting from | Command | Connection |
| --- | --- | --- |
| At home | `ssh myserver` | Connects directly to the server’s LAN address |
| Away from home | `ssh myserver-ts` | Connects to the server’s Tailscale address over my private Tailscale network |

## How I inventory the lab

I use a [shell script](collect.sh) to collect a dated inventory over SSH. Each run records disk usage, network interfaces, listening ports, systemd services, and scheduled timers. I keep the snapshots locally so I can compare them after a change. For example, the inventory shows both how much space is available on the server when I’m planning a large transfer.
