# From manual checks to working alerts

Start with one question per session. Check a box in the [roadmap](../../ROADMAP.md) only after the corresponding test passes. Commands under **workstation** assume the homelab checkout. **Server** means a shell on child-titan. Keep real reports, addresses, credentials and screenshots private.

## Starting point

The two December 12 snapshots returned SMART as `unavailable` with a missing command or file. On December 15 the workstation had no loaded audit timer, a batch login failed, and I found no local ntfy environment file in the checkout. These observations describe gaps in monitoring. They tell me nothing conclusive about disk condition.

The workstation's `serverstatus` is useful for a quick interactive check. Its CPU package reading covers a short sample and excludes the rest of the laptop. The audit CLI keeps history and evaluates rules independently. Its scheduled run should never wait for a sudo password.

## 1. Establish disk health

**Server.** Follow the [disk checklist](disk-health.md) to identify the physical HDD and run the first interactive read. Keep the date, overall result, power-on hours, temperature and sector counters. Write down which readings are missing. If the drive shows trouble, prioritize irreplaceable data and delay benchmarks, lengthy tests and upgrades.

**Workstation.** After a successful manual read, check whether the ordinary collector can see it.

```sh
./collect.sh myserver --format json
python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["probes"]["smart"])' FIRST.json
```

Replace `FIRST.json` with the printed filename. A useful reading has `status` equal to `ok` and a boolean for the intended disk. A false value needs attention. A missing or null reading means coverage is incomplete. A successful privileged read and a failed audit read can coexist. Check the remote account's PATH and permissions before changing anything.

## 2. Prove a backup can be restored

**Before automation.** List the files that only exist on the server. Include personal files, Samba configuration and a Pi-hole configuration export. Mark replaceable downloads separately. Choose a physically independent destination, verify available space and keep recovery credentials somewhere accessible if the laptop fails.

**Practice on the machine with the external drive attached.** Use one small, closed, non-sensitive file and a new empty Restic repository. Replace the three assignments below. Verify the external drive's identity with `lsblk -f` and `findmnt`. Stop if the mount is absent. Run commands individually and stop on errors.

```sh
drive=/path/to/mounted/ssd
source_file=/absolute/path/to/sample.txt
repo="$drive/restore-practice"
mountpoint "$drive"
findmnt --target "$drive"
restic -r "$repo" init
restic -r "$repo" backup "$source_file"
restic -r "$repo" snapshots
restic -r "$repo" check --read-data
target=$(mktemp -d)
restic -r "$repo" restore latest --target "$target"
cmp "$source_file" "$target$source_file"
```

Initialize only once. The test uses an absolute path and a single snapshot. For a real restore, select the intended snapshot ID and inspect `restic ls` first. Confirm `cmp` exits 0 and open the restored copy. Record recovery time and what you needed to recover it. A small sample proves the procedure only.

**Next.** Back up the real data with the appropriate application exports. A workstation job sees only the server files it can actually access. Verify the source mount, expected files and destination identity before each run. Test recovery of one real file and a configuration export to a different folder. Schedule backups and periodic integrity checks separately, report missed runs, and postpone pruning until recovery works. Keep an offline copy. [Restic restore guide](https://restic.readthedocs.io/en/stable/050_restore.html)

## 3. Give the scheduled audit a restricted login

**Workstation and server.** Keep the normal admin login available. First read [the transport code](../../audit.py) and [security model](../security/security-model.md). The collector sends Python source to the remote interpreter on stdin. A key allowed to execute that interpreter with arbitrary input could run other code as the audit user.

1. Create a dedicated unprivileged audit account and separate SSH identity. Keep the key outside Git. Prefer an unlocked agent accessible to the user service. Test again after a fresh login. Avoid granting sudo, Docker socket access or raw disk access.
2. On the server, install a reviewed copy of [probe.py](../../probe.py) at an admin-owned path such as `/usr/local/lib/homelab/probe.py`. Keep the file and parent directories unwritable by the audit user. Compare checksums after copying and after future updates.
3. Limit the audit key in the account's authorized keys to a fixed command. The example below matches the policy that disables Podman. Substitute only the public key. Keep the allowed probe list aligned with the private policy. The forced command ignores the incoming Python source and requested command. Never evaluate `SSH_ORIGINAL_COMMAND`.

```text
restrict,command="/usr/bin/python3 -I -B /usr/local/lib/homelab/probe.py podman" ssh-ed25519 PUBLIC_KEY_DATA
```

4. On the workstation create a separate alias such as `homelab-audit` in the private SSH config with the server hostname, audit user, dedicated IdentityFile and IdentitiesOnly enabled. Verify the host fingerprint independently. Copy the reviewed host policy under the new alias in `private/config.json`. History and baselines are per alias.
5. Request a harmless `echo` over that alias. The forced command should return the inventory instead of the requested text. Keep the response private. Then run the exact batch check below. An interactive login alone does not prove the timer will work.

```sh
ssh -T -o BatchMode=yes -o ControlPath=none -o StrictHostKeyChecking=yes homelab-audit 'echo unexpected-shell' </dev/null
python3 audit.py check --host homelab-audit --config private/config.json --batch
```

**Pass.** No password prompt, a fresh valid snapshot in `private/history/homelab-audit/`, expected probe coverage, and no ordinary shell through the dedicated key. Inspect warnings before continuing. If the key is too permissive, remove its authorization and retest the separate admin login. [OpenSSH authorized key options](https://man.openbsd.org/sshd#AUTHORIZED_KEYS_FILE_FORMAT)

## 4. Extend SMART coverage

**Development project.** Follow the [probe extension plan](disk-health.md#extend-the-audit). Keep these tests separate from scheduling. A timer can collect useful service data while SMART work is pending. Mark the coverage gap explicitly.

## 5. Verify the daily timer

**Workstation.** Follow [the timer instructions](../audit/automation.md#optional-automation-on-the-workstation). In the installed service use the exact alias tested above. Run the service manually first, then verify an actual scheduled capture. The workstation must be available. If it is away from home, a LAN-only failure may mean the route is unavailable.

For checks while the laptop is off, plan a separate server-local collector with its own history. A server cannot report its own complete power loss. Use an independent observer for that case.

## 6. Deliver and test alerts

**Workstation and phone.** Follow [the ntfy procedure](../audit/automation.md#test-ntfy-delivery). Start with a dedicated test topic and synthetic counts. Then test a real rule in a temporary unit with a private test policy. Verify the installed service separately with normal thresholds and confirm the next scheduled capture.

The current notification contains aggregate counts. For richer alerts, add an allowlist of safe finding codes and test redaction before sending details. Keep paths, serial numbers, command output and private hostnames out of notifications.

## 7. Add Uptime Kuma

**Optional pilot on a Docker host.** Choose a separate always-on observer if possible. If using child-titan itself, record idle CPU, RAM and disk use before starting and again after a day. Check port 3001 is free. The example binds the dashboard to loopback and stores its database in a named volume.

```sh
docker run -d --name uptime-kuma --restart unless-stopped \
  -p 127.0.0.1:3001:3001 -v uptime-kuma:/app/data louislam/uptime-kuma:2
```

If deployed on child-titan, run `ssh -N -L 3001:127.0.0.1:3001 myserver` on the workstation and open `http://127.0.0.1:3001`. Create the admin account. Configure monitors using targets reachable **from the container**. Container loopback points back to the container.

| Check | Success proves | Also test manually |
| --- | --- | --- |
| DNS query for `example.org` using Pi-hole as resolver | A query got an answer | A LAN client uses that resolver |
| TCP 445 | Samba accepts connections | An authorized client can open a file |
| TCP 22 | SSH accepts connections | The restricted audit can collect a snapshot |

Start with a 60-second interval and two retries. Add a disposable test endpoint. Stop only that endpoint, verify a down alert, restart it and verify recovery. Record detection time and any false alarms. Avoid stopping household DNS for a test. Stop the pilot with `docker stop uptime-kuma` and preserve its volume. [Upstream installation guide](https://github.com/louislam/uptime-kuma#how-to-install)

## Keep evidence

For each session record the date, machine, one change, expected result, observed result, undo step and next check. Keep raw evidence under `private/`. Publish only a sanitized summary. A useful first case study would show how a previously unavailable SMART reading became a verified scheduled result.

[Roadmap](../../ROADMAP.md) · [Audit guide](../../AUDIT.md) · [Maintenance](../../UPDATES.md)
