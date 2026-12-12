# Recovered HDD checks on the server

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

If the package is absent, inspect `apt -s install --no-install-recommends smartmontools` after refreshing indexes. Installation can include a monitoring daemon. Decide separately whether it is warranted. The audit never installs packages or uses sudo. Start with an interactive health read using your existing admin login. For unattended collection, a future root-owned, fixed-device helper could periodically publish only a timestamp, pass/fail and selected counters in a read-only file. Restrict the reader to that file and reject stale results. Avoid raw disk group membership and broad passwordless smartctl access. I have yet to verify a successful live SMART reading. The current probe reads only overall status when directly permitted. [smartctl manual](https://manpages.ubuntu.com/manpages/bionic/man8/smartctl.8.html)

[Home](../../README.md) · [Audit guide](../../AUDIT.md) · [Maintenance](../../UPDATES.md)
