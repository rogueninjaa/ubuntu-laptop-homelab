# History and optional automation

These are workstation instructions. The timer and notifications are examples. I have not verified deployment. Start with the [configuration](configuration.md) and a [manual capture](quickstart.md).

## Approved baselines and cleanup

After reviewing a successful capture, copy its JSON file to a distinct location outside rotating history. Choose a fresh filename for each approval.

```sh
mkdir -p -m 700 private/baselines
cp -n FIRST.json private/baselines/myserver-v1.json
python3 audit.py check --host myserver --config private/config.json --baseline private/baselines/myserver-v1.json
```

Use the baseline flag on every run that should compare to that fixed version. An ordinary rolling comparison highlights the first appearance of a change. The fixed comparison keeps showing it until the configuration is restored or you approve another baseline.

The optional `--prune` flag removes older matching JSON snapshots from this alias's check directory after a successful save. With retention 14 it keeps the newest fourteen. A lock rejects overlapping checks for the same alias. Keep manual files outside that directory. A snapshot with a denied probe can still be a valid capture. Review coverage before approving a baseline.

## Optional automation on the workstation

The example units assume this checkout is at `~/Documents/homelab`. Review the paths and alias first. Run the following batch check manually before installing a timer. If it cannot authenticate without prompting, keep using interactive checks until that is resolved.

```sh
python3 audit.py check --host myserver --config private/config.json --batch
```

The sample timer uses a daily calendar with up to five minutes of randomized delay and persistent catch-up for a missed event. Check for existing units before copying. To schedule a daily run in your user session, use the following commands **only when you want to enable scheduling**.

```sh
mkdir -p ~/.config/systemd/user
cp examples/homelab-audit.service examples/homelab-audit.timer ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now homelab-audit.timer
systemctl --user list-timers homelab-audit.timer
```

The service discards stdout to keep findings out of the journal. Review saved snapshots under `private/history/myserver/` with report, health and diff. Warning and critical findings count as completed runs in systemd. Check operational failures with `systemctl --user status homelab-audit.service`. To stop scheduling, run `systemctl --user disable --now homelab-audit.timer`. Runs depend on the workstation being available and its user manager running.

For optional HTTPS ntfy delivery, store `NTFY_URL=https://notify.example.invalid/private-topic` and optionally `NTFY_TOKEN` in a mode-600 file under `private/ntfy.env`, using your own endpoint. Put each assignment on its own line. Add `EnvironmentFile=%h/Documents/homelab/private/ntfy.env` under `[Service]` in the installed service and append `--notify` to ExecStart. You can append `--prune` or `--baseline private/baselines/myserver-v1.json` independently. Reload the user manager after edits.

Only explicit notification runs with warnings or critical findings send a POST. The body contains aggregate counts across both groups. HTTPS with one topic path is required. Authentication uses a bearer header. Redirects are rejected. A failed notification returns 3 after saving the snapshot. There is no automatic retry. SSH transport failures can notify, while local configuration and data errors go to stderr.

Review the [service](../../examples/homelab-audit.service) and [timer](../../examples/homelab-audit.timer) together. Because the unit accepts exit 2, a CLI syntax error can also look successful to systemd. Test edited arguments interactively and verify that a fresh snapshot exists after a scheduled run.

[Home](../../README.md) · [Audit guide](../../AUDIT.md) · [Maintenance](../../UPDATES.md)
