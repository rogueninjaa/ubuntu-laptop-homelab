# Routine Ubuntu updates on child-titan

## Before updating

On the laptop, open a terminal at the repository root. Keep this terminal for the inventory commands. Use a second terminal for `ssh myserver`. The examples use `myserver`. Substitute `myserver-ts` consistently if using the remote route. Keep the same alias for both inventories. See the [audit guide](../../AUDIT.md) for interpreting the results.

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

Review [drive health](disk-health.md) before a large write. Keep any [firewall changes](../security/firewall.md) in a separate window.

## Review and apply

```sh
sudo apt update --error-on=any
apt list --upgradable
apt-mark showhold
apt -s upgrade
```

Run the commands above on the server, stopping if the index refresh fails. Refreshing indexes updates the package list. The simulation previews the proposed transaction. Review removals, holds, disk requirements, and changes that could interrupt DNS or remote access.

**Before installing packages**, in the original laptop terminal, run the following from the repository. Capture the refreshed APT state. Stop if capture fails. Replace the placeholder with the exact JSON path printed by the collector. Review health before continuing. Exit 1 can indicate a pending reboot. Investigate critical findings (exit 2) before upgrading. An operational error of 3 requires investigation.

```sh
./collect.sh myserver --format both
before='REPLACE_WITH_PRINTED_JSON_PATH'
python3 audit.py report "$before"
python3 audit.py health "$before"
```

Check that the printed timestamp matches this run. Keep this terminal open. Avoid concurrent scheduled checks and pruning during maintenance. APT inventory uses simulated dist-upgrade, so the proposal may differ from a routine upgrade.

**Back on the server**, continue after the package indexes refresh successfully. Review kernel, SSH, Samba, Docker and Tailscale changes. If packages are deferred, read APT's explanation and check for phasing or explicit holds. If the proposal looks right, run `sudo apt upgrade` interactively. Read configuration-file prompts and inspect the diff before replacing a local change. If unattended upgrades hold the package lock, let them finish. Treat a distribution release upgrade, a Pi-hole application update and a container image update as separate maintenance tasks.

```sh
sudo apt upgrade
```

## Verify the result

On the server, check the transaction and services.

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

Then test the services from the workstation.

- Open a **new** SSH session over the LAN and, when available, via Tailscale.
- Run `dig @SERVER_LAN_IP example.org A` with the Pi-hole LAN address. Expect a timely answer with status `NOERROR` and an address. Query a domain on your own blocklist and confirm the block in Pi-hole's query log.
- Open the **games** Samba share in Files with your usual login and read a known file. If you rely on uploads, copy a small test file and reopen it.

If a reboot is requested, schedule it when you have a way to reach the laptop locally if SSH fails. Once the transaction finishes cleanly, backups are verified and nobody needs the services, run `sudo systemctl reboot` on the server. Expect the SSH session to disconnect and local DNS to pause. After reboot, reconnect, run `uptime -s` and `uname -r`, and repeat the service and client checks. Record the date, remaining updates, reboot status and anything that needs follow-up.

In the original laptop terminal, verify the saved path and compare the new state directly with the pre-upgrade capture.

```sh
python3 audit.py check --host myserver --baseline "${before:?Set before to the reviewed pre-upgrade JSON path}"
```

This saves the second inventory and prints health and changes. If the shell was closed, recover the exact reviewed path from the manual capture beside collect.sh and set `before` to it. Verify the running kernel, remaining proposed packages, reboot flag, uptime and service status against the transaction. Record only a sanitized result in public documentation. A reboot alone need not change the kernel version.

[Home](../../README.md) · [Audit guide](../../AUDIT.md) · [Maintenance](../../UPDATES.md)
