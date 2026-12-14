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

## Extend the audit

Start with the interactive reading above. If installation is needed, review the simulated transaction and then run `sudo apt install --no-install-recommends smartmontools` on the server. Check the command path again. Identify the disk with `lsblk -o NAME,TYPE,SIZE,MODEL,MOUNTPOINTS` if the root source is a mapper or partition.

| ATA attribute | What to record |
| --- | --- |
| 5 | Reallocated sectors and any increase since the last reading |
| 9 | Power-on time in the vendor's reported units |
| 194 | Temperature if the model exposes a usable reading |
| 197 and 198 | Pending and offline uncorrectable sectors, including any new nonzero counts |

Use the model's definitions. Missing fields stay unknown. Keep monitoring timestamps separate from the drive's power-on time.

1. **Collect.** In a private test environment compare `smartctl -j -H -A` on the verified disk with the human-readable report. Keep only selected counters and overall status. A nonzero exit is a bitmask and can accompany valid health data. [smartctl exit status](https://manpages.debian.org/bookworm-backports/smartmontools/smartctl.8.en.html#EXIT_STATUS)
2. **Separate privileges.** Design a root-owned server task that reads only the fixed disk and atomically replaces a small, group-readable result. Record UTC capture time. For an hourly job, try treating readings older than two hours as stale. Test the reader as the audit account. Do not let it edit the task, executable, result or parent directory.
3. **Integrate.** Today `probe.py` reads overall health directly. A result file alone changes nothing. Add a reader, preserve the boolean map expected by `inventory.py` and plan a versioned schema change for extra fields. Check the exact probe-set validation in `audit.py`, then update `rules.py`, reports and fixtures together. Keep old snapshots readable.
4. **Test offline.** Cover healthy, failed, unreadable, stale, malformed, missing attribute and increasing-count fixtures. A missing value must never turn into a healthy zero. Run `python3 -m unittest discover -s tests -v` on the workstation.
5. **Verify live.** Compare two scheduled captures against an interactive reading. Once the data is reliable, consider changing the alias's SMART policy from optional to required so missing readings raise a warning. If the new reader fails, revert it and expose the coverage gap again.

[Home](../../README.md) · [Audit guide](../../AUDIT.md) · [Maintenance](../../UPDATES.md)
