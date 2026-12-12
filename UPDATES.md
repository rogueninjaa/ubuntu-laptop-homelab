# Routine Ubuntu updates on child-titan

## Before updating

On the laptop, open a terminal in `~/Documents/homelab`. Keep this terminal for the inventory commands. Use a second terminal for `ssh myserver`. Keep the same alias for both inventories. See the [audit guide](AUDIT.md) for interpreting the results.

Connect with `ssh myserver` at home or `ssh myserver-ts` over Tailscale. Keep that connection open and confirm a second SSH session works. Plan for a short DNS interruption at home if Pi-hole restarts. Choose a time when nobody is transferring files to the games share. Verify a recent recoverable backup of the files you care about, the Samba configuration, and the Pi-hole configuration.

Run these on the server to record the starting state.

```sh
date -Is
uname -r
df -h / /boot
df -i /
systemctl --failed
systemctl is-active ssh pihole-FTL smbd tailscaled
```

Investigate low disk space or inodes, especially before a kernel update. Note any services already stopped so you can tell what changed.

### Read-only firewall review on the server

```sh
sudo ufw status verbose
sudo ufw show added
if command -v nft >/dev/null; then sudo nft list ruleset; fi
if command -v iptables-save >/dev/null; then sudo iptables-save; fi
if command -v ip6tables-save >/dev/null; then sudo ip6tables-save; fi
```

Keep the output local. The first command shows whether UFW is active and the second shows saved user rules. A permission error leaves the state unknown. Inspect input and forwarding hooks, policies, ordering and any Tailscale or Docker chains. The iptables tools can show the same rules as nftables. An inactive UFW can coexist with active kernel filtering. A missing tool limits what this check establishes. Also check `ip -brief address` and `sudo ss -lntup` locally to verify interfaces, address families, listeners and port owners.

### Proposed UFW policy for a separate maintenance window

This is a design for review. Start with allow outgoing and deny unsolicited incoming traffic after adding exceptions. Preserve existing forwarding behavior until you have checked for routing, exit-node and container dependencies. Confirm the actual administrator addresses, LAN ranges, IPv6 usage and interface names before selecting sources.

| Source and interface | Proposed inbound traffic | Reason |
| --- | --- | --- |
| Trusted administrator on wired LAN and authorized Tailscale peer on tailscale0 | TCP 22 | Keep both SSH paths available. |
| Home clients on wired LAN | UDP and TCP 53 | Pi-hole serves DNS over both transports. Add authorized tailnet clients only if they use this resolver. |
| Administrator on wired LAN | TCP 80 and 443 where used | Preserve the Pi-hole web interface and redirects after confirming the listeners. |
| Trusted file clients on wired LAN and authorized Tailscale peer on tailscale0 | TCP 445 | Modern Samba access by direct share address. Check for legacy NetBIOS use before restricting TCP 139 or UDP 137–138. |

Apply equivalent source restrictions to any required IPv6 traffic. Keep Tailscale’s own netfilter integration and review tailnet grants because an earlier accept rule may bypass UFW restrictions. Outbound connectivity generally suffices for Tailscale. An exception for its UDP listening port can help direct connections if testing shows a need. Docker port publishing can also bypass UFW. Revisit the policy before deploying containers.

For a syntax preview only, in an SSH session from the intended LAN admin computer, verify the current client and SSH port before previewing a single rule.

```sh
printf '%s\n' "$SSH_CONNECTION"
sudo ufw --dry-run allow in on eno1 proto tcp from "${SSH_CONNECTION%% *}" to any port 22
```

The preview does not activate any rules or prove reachability. Before eventual activation, arrange local console recovery, record existing policy and stage both admin paths first. Test fresh SSH sessions from LAN and Tailscale, DNS, web administration and Samba after activation. If newly enabled UFW blocks access, use the local console to restore the prior policy. Keep this work separate from the Ubuntu upgrade so the comparison has a clear cause.

[Ubuntu firewall guide](https://ubuntu.com/server/docs/firewalls/) · [Tailscale firewall modes](https://tailscale.com/docs/features/firewall-mode) · [Tailscale connectivity](https://tailscale.com/docs/reference/faq/firewall-ports) · [Docker firewall behavior](https://docs.docker.com/engine/network/packet-filtering-firewalls/)

### Recovered HDD checks on the server

```sh
findmnt -no SOURCE /
lsblk -d -o NAME,TYPE,SIZE,ROTA
dpkg-query -W -f='${Status}\n' smartmontools
command -v smartctl
sudo journalctl -k -b --no-pager | grep -Ei 'I/O error|uncorrectable|failed command|ata[0-9].*reset|EXT4-fs error'
```

The last command searches this boot for storage symptoms. No matches cannot establish disk health. Check the whole disk backing the root partition. If the device is still /dev/sda and smartctl is installed, run the following read-only check interactively.

```sh
sudo /usr/sbin/smartctl -q noserial -H -A /dev/sda
```

Review overall health and raw ATA attributes 5 (reallocated sectors), 197 (pending sectors) and 198 (offline uncorrectable sectors) if supported. Meanings vary by vendor. Preserve a dated private record to spot increases. A passing overall check can coexist with bad sectors. Prioritize recovering important data before upgrades if you see failed health, pending or uncorrectable sectors, rising reallocations or repeated I/O errors.

If the package is absent, inspect `apt -s install --no-install-recommends smartmontools` after refreshing indexes. Installation can include a monitoring daemon. Decide separately whether it is warranted. The audit never installs packages or uses sudo. Start with an interactive health read using your existing admin login. For unattended collection, a future root-owned, fixed-device helper could periodically publish only a timestamp, pass/fail and selected counters in a read-only file. Restrict the reader to that file and reject stale results. Avoid raw disk group membership and broad passwordless smartctl access. The current probe reads only overall status when directly permitted. [smartctl manual](https://manpages.ubuntu.com/manpages/bionic/man8/smartctl.8.html)

## Review and apply

```sh
sudo apt update --error-on=any
apt list --upgradable
apt-mark showhold
apt -s upgrade
```

Run the commands above on the server, stopping if the index refresh fails. Refreshing indexes updates the package list. The simulation previews the proposed transaction. Review removals, holds, disk requirements, and changes that could interrupt DNS or remote access.

**Before installing packages**, in the original laptop terminal, run the following from the repository. The first line captures the refreshed APT state. Only continue with the second line if capture completed successfully. A warning exit of 1 can represent the pending reboot. An operational error of 3 requires investigation.

```sh
python3 audit.py check --host myserver
before=$(ls -1t private/history/myserver/inventory-*.json | head -n 1)
printf '%s\n' "$before"
python3 audit.py report "$before"
```

Check that the printed timestamp matches this run. Keep this terminal open. Avoid concurrent scheduled checks and pruning during maintenance. APT inventory uses simulated dist-upgrade, so the proposal may differ from a routine upgrade.

**Back on the server**, continue after the package indexes refresh successfully. Review kernel, SSH, Samba, Docker and Tailscale changes. If packages are deferred, read APT's explanation and check for phasing or explicit holds. If the proposal looks right, run `sudo apt upgrade` interactively. Read configuration-file prompts and inspect the diff before replacing a local change. If unattended upgrades hold the package lock, let them finish. Treat a distribution release upgrade, a Pi-hole application update and a container image update as separate maintenance tasks.

```sh
sudo apt upgrade
```

## Verify the result

```sh
tail -40 /var/log/apt/history.log
sudo tail -60 /var/log/apt/term.log
sudo dpkg --audit
sudo apt-get check
systemctl --failed
systemctl is-active ssh pihole-FTL smbd tailscaled
if test -f /run/reboot-required; then cat /run/reboot-required; fi
```

Match the transaction time and command to your update. Look for an end time, package configuration failures, dependency errors, or new failed units. A clean `dpkg --audit` prints nothing. For errors since the update, run `sudo journalctl -p err --since 'YYYY-MM-DD HH:MM:SS'` with the transaction start time. For automatic updates, also check `/var/log/unattended-upgrades/unattended-upgrades.log`. [Ubuntu security update documentation](https://documentation.ubuntu.com/security/security-updates/)

Test the things you use from the laptop:

- Open a **new** SSH session over the LAN and, when available, via Tailscale.
- Run `dig @SERVER_LAN_IP example.org A` with the Pi-hole LAN address. Expect a timely answer with status `NOERROR` and an address. Query a domain on your own blocklist and confirm the block in Pi-hole's query log.
- Open the **games** Samba share in Files with your usual login and read a known file. If you rely on uploads, copy a small test file and reopen it.

If a reboot is requested, schedule it when you have a way to reach the laptop locally if SSH fails. Once the transaction finishes cleanly, backups are verified and nobody needs the services, run `sudo systemctl reboot` on the server. Expect the SSH session to disconnect and local DNS to pause. After reboot, reconnect, run `uptime -s` and `uname -r`, and repeat the service and client checks. Record the date, remaining updates, reboot status and anything that needs follow-up.

In the original laptop terminal, verify the saved path and compare the new state directly with the pre-upgrade capture.

```sh
python3 audit.py check --host myserver --baseline "${before:?Set before to the reviewed pre-upgrade JSON path}"
```

This saves the second inventory and prints health and changes. If the shell was closed, recover the exact reviewed path from history and set `before` to it. Verify the running kernel, remaining proposed packages, reboot flag, uptime and service status against the transaction. Record only a sanitized result in public documentation. A reboot alone need not change the kernel version.
