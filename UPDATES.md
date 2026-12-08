# Routine Ubuntu updates on child-titan

## Before updating

Connect with `ssh myserver` at home or `ssh myserver-ts` over Tailscale. Keep that connection open and confirm a second SSH session works. Plan for a short DNS interruption at home if Pi-hole restarts. Choose a time when nobody is transferring files to the games share. Verify a recent recoverable backup of the files you care about, the Samba configuration, and the Pi-hole configuration.

Run these on the server to record the starting state.

```sh
date -Is
uname -r
df -h / /boot
df -i /
systemctl --failed
systemctl is-active ssh pihole-FTL smbd tailscaled docker
docker ps -a --format 'table {{.Names}}\t{{.Status}}'
```

Investigate low disk space or inodes, especially before a kernel update. Note any services or containers already stopped so you can tell what changed.

## Review and apply

```sh
sudo apt update --error-on=any
apt list --upgradable
apt-mark showhold
apt -s upgrade
```

Continue after the package indexes refresh successfully. Review kernel, SSH, Samba, Docker and Tailscale changes. If packages are deferred, read APT's explanation and check for phasing or explicit holds. If the proposal looks right, run `sudo apt upgrade` interactively. Read configuration-file prompts and inspect the diff before replacing a local change. If unattended upgrades hold the package lock, let them finish. Treat a distribution release upgrade, a Pi-hole application update and a container image update as separate maintenance tasks.

## Verify the result

```sh
tail -40 /var/log/apt/history.log
sudo tail -60 /var/log/apt/term.log
sudo dpkg --audit
sudo apt-get check
systemctl --failed
systemctl is-active ssh pihole-FTL smbd tailscaled docker
docker ps -a --format 'table {{.Names}}\t{{.Status}}'
if test -f /run/reboot-required; then cat /run/reboot-required; fi
```

Match the transaction time and command to your update. Look for an end time, package configuration failures, dependency errors, new failed units or repeatedly restarting containers. A clean `dpkg --audit` prints nothing. For errors since the update, run `sudo journalctl -p err --since 'YYYY-MM-DD HH:MM:SS'` with the transaction start time. For automatic updates, also check `/var/log/unattended-upgrades/unattended-upgrades.log`. [Ubuntu security update documentation](https://documentation.ubuntu.com/security/security-updates/)

Test the things you use from the laptop:

- Open a **new** SSH session over the LAN and, when available, via Tailscale.
- Run `dig @SERVER_LAN_IP example.org A` with the Pi-hole LAN address. Expect a timely answer with status `NOERROR` and an address. Query a domain on your own blocklist and confirm the block in Pi-hole's query log.
- Open the **games** Samba share in Files with your usual login and read a known file. If you rely on uploads, copy a small test file and reopen it.
- For each expected Docker workload, check its usual application endpoint. Compare the container list with the pre-update list.

If a reboot is requested, schedule it when you have a way to reach the laptop locally if SSH fails. After reboot, reconnect, run `uptime -s` and `uname -r`, and repeat the service and client checks. Record the date, remaining updates, reboot status and anything that needs follow-up.
