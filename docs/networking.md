# Home network and remote access

A single Ethernet cable runs from the living room to my room. An unmanaged switch there connects my laptop and a second router that I repurposed as a Wi-Fi access point.

The [network diagram](../README.md#network) shows the two branches. The server negotiated 1000 Mbit/s with the router. My wired workstation crosses the 100 Mbit/s switch, so that path has a theoretical ceiling of 12.5 MB/s before overhead. I have yet to benchmark it separately from the disk and Samba.

My home internet connection is about 100 Mbit/s down and 20 Mbit/s up. For uploads from university to my home server, the relevant limits are cellular upload speed and my home's download speed. I have observed cellular speeds around 50 Mbit/s at university, though the upload rate needs to be confirmed separately. At a sustained 50 Mbit/s upload rate, the theoretical transfer ceiling would be 6.25 MB/s before overhead.

## DNS filtering with Pi-hole

At first I let the router assign the server’s address. It kept the same IP even after I restarted the router or moved the cable to a different port. Once I started using the server for DNS, I used the router’s admin dashboard to give it a fixed LAN address. That way, each device can keep pointing to the same DNS server.

I manually changed the DNS setting on each device in my home to use Pi-hole. When a device looks up an advertising domain on a blocklist, Pi-hole blocks that lookup. I use Pi-hole’s web interface to monitor DNS activity and see which requests it blocks. On the Ubuntu host, Pi-hole’s DNS service runs as `pihole-FTL.service`.

Pi-hole forwards queries that need upstream resolution to Quad9. These are public resolver endpoints. Its primary DNS address is `9.9.9.9` and its secondary DNS address is `149.112.112.112`. I chose Quad9 because it blocks known malicious domains, including those used for phishing or distributing malware. This adds upstream protection alongside Pi-hole’s local ad blocking. [Quad9 DNS services](https://quad9.net/service/service-addresses-and-features/)

Quad9 validates DNSSEC signatures for signed domains and does not retain end-user IP addresses in its DNS query logs. [Quad9 privacy policy](https://quad9.net/privacy/policy/)

### Adult-content filtering

On `child-titan`, Pi-hole uses [Steven Black’s pornography-only list](https://raw.githubusercontent.com/StevenBlack/hosts/master/alternates/porn-only/hosts) alongside its existing blocklist. It covers devices that use Pi-hole for DNS. To restore it, add the linked URL under **Lists** as a blocklist, assign it to the client groups to filter, and run **Tools → Update Gravity**.

From a client, run `dig +short pornhub.com A` and `dig +short example.org A`. On this setup the blocked domain returns `0.0.0.0` and the ordinary domain returns public addresses. To undo the change, disable the pornography-only list and update gravity again.

## Shared storage with Samba

I set up a Samba share called `games` for games I come back to during the holidays or summer. With a 100 Mbps internet connection, downloading a large game a second time can take hours. Keeping a copy on the server lets me free up space on my laptop between sessions and copy the files back over the LAN when I want to play again.

I open the share in my laptop’s file manager and copy files between the server and my local folders. The [HDD read benchmark](hardware.md#hdd-read-speed) suggests that a gigabit switch would speed up large copies from the server. If the workstation, cabling and router ports all support gigabit, the wired path’s theoretical ceiling rises from 12.5 to 125 MB/s. At that point the HDD, server CPU and Samba overhead could limit throughput.

To measure the improvement, I’ll record the negotiated link speeds, run `iperf3` between the two machines and time the same large file transfer in each direction before and after replacing the switch. I’ll report reads and writes separately.

### Opening the games share away from home

At home I use **server-storage** in Ubuntu Files over the LAN. Both bookmarks use the `server-storage` alias. Files builds its Connected label from the share name and host. The original `games` path still works for older clients.

To restore the alias, back up `/etc/samba/smb.conf` and add this section after the existing `[games]` definition.

```ini
[server-storage]
    copy = games
```

Run `sudo testparm -s` and confirm both shares have the same path and access rules before running `sudo smbcontrol smbd reload-config`. Open `smb://SERVER_LAN_IP/server-storage/` in Files and check that the expected folders appear.

With the server online and my laptop connected to Tailscale, I can use the **server-storage (Tailscale)** bookmark in Ubuntu Files. To enter the address manually, I open Files, press **Ctrl+L**, enter `smb://SERVER_TAILSCALE_IP/server-storage/`, and press **Enter**. I substitute the server’s address from Tailscale for `SERVER_TAILSCALE_IP`. If prompted, I use the same Samba login I use at home.

To verify remote uploads, connect the laptop to a phone hotspot using mobile data, open the share, and copy a small file into it. Reopen the file from the share to verify the transfer. This off-site test is pending.

## How I connect

I keep two SSH aliases on my laptop. Both connect to the same Ubuntu server.

| Where I’m connecting from | Command | Connection |
| --- | --- | --- |
| At home | `ssh myserver` | Connects directly to the server’s LAN address |
| Away from home | `ssh myserver-ts` | Connects to the server’s Tailscale address over my private Tailscale network |

I run [collection](audit/quickstart.md) on the workstation. Use the same alias throughout a comparison. Keep the router reservation, addresses, SSH configuration and credentials in private records.

[Home](../README.md)
