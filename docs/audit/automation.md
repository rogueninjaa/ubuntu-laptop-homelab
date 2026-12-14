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

For a [dedicated restricted login](../operations/monitoring.md#3-give-the-scheduled-audit-a-restricted-login), substitute `homelab-audit` for `myserver` in the manual check, installed service and history path. Match the alias in the private policy. The sample service uses the admin alias by default.

The sample timer uses a daily calendar with up to five minutes of randomized delay and persistent catch-up for a missed event. Check for existing units before copying. To schedule a daily run in your user session, use the following commands **only when you want to enable scheduling**.

```sh
mkdir -p ~/.config/systemd/user
cp -n examples/homelab-audit.service examples/homelab-audit.timer ~/.config/systemd/user/
# Review the installed ExecStart and select the tested alias before continuing.
nvim ~/.config/systemd/user/homelab-audit.service
systemctl --user daemon-reload
systemctl --user start homelab-audit.service
systemctl --user show homelab-audit.service -p Result -p ExecMainStatus
# Confirm a new snapshot exists and review it before enabling the timer.
systemctl --user enable --now homelab-audit.timer
systemctl --user list-timers homelab-audit.timer
```

The service discards stdout to keep findings out of the journal. Review saved snapshots under `private/history/myserver/` with report, health and diff. Warning and critical findings count as completed runs in systemd. Check operational failures with `systemctl --user status homelab-audit.service`. To stop scheduling, run `systemctl --user disable --now homelab-audit.timer`. Runs depend on the workstation being available and its user manager running.

After the first scheduled time, check `systemctl --user list-timers --all homelab-audit.timer` and `journalctl --user -u homelab-audit.service -n 20 --no-pager`. Match LAST to a **new** JSON timestamp in the selected alias directory. Run `python3 audit.py health SNAPSHOT.json --config private/config.json`. A completed oneshot service can be inactive between runs. If a manual check works but the timer fails, compare the service's SSH agent access, working directory and network route with your interactive session.

## Test ntfy delivery

Use a separate test topic on an HTTPS server with [access controls](https://docs.ntfy.sh/subscribe/api/#authentication). Subscribe from the phone and confirm the publishing identity has access. Keep the token out of command history. On the workstation, create the private file without overwriting an existing one.

```sh
mkdir -p -m 700 private
(umask 077 && touch private/ntfy.env)
chmod 600 private/ntfy.env
git check-ignore private/ntfy.env
nvim private/ntfy.env
```

For optional HTTPS ntfy delivery, store `NTFY_URL=https://notify.example.invalid/private-topic` and optionally `NTFY_TOKEN` in a mode-600 file under `private/ntfy.env`, using your own endpoint. Put each assignment on its own line. Add `EnvironmentFile=%h/Documents/homelab/private/ntfy.env` under `[Service]` in the installed service and append `--notify` to ExecStart. You can append `--prune` or `--baseline private/baselines/myserver-v1.json` independently. Reload the user manager after edits.

Only explicit notification runs with warnings or critical findings send a POST. The body contains aggregate counts across both groups. HTTPS with one topic path is required. Authentication uses a bearer header. Redirects are rejected. A failed notification returns 3 after saving the snapshot. There is no automatic retry. SSH transport failures can notify, while local configuration and data errors go to stderr.

**Delivery test.** This command sends one real synthetic notification. Run it only when the test subscriber is ready. It uses the same Python publisher and a temporary user unit. It does not stop a service or edit a snapshot.

```sh
systemd-run --user --wait --pipe --collect \
  --working-directory="$PWD" --property="EnvironmentFile=$PWD/private/ntfy.env" \
  /usr/bin/python3 -c 'from collections import Counter; from audit import notify; notify(Counter(warning=1))'
```

Expect zero critical and one warning on the phone. An HTTP success alone does not verify phone delivery. If delivery fails, check the subscription, token scope and device notification settings. Never print the token to diagnose it.

**Controlled rule test.** Use a temporary unit to leave the normal service and its thresholds alone. Choose a fresh test filename, substitute your tested alias and avoid the timer's scheduled window.

1. Run `cp -n private/config.json private/alert-test.json`. Edit only the test copy. Set the selected host's `disk_warning` just below the last observed root usage percentage. Keep it positive and below `disk_critical`.
2. Preview the result with `python3 audit.py health SNAPSHOT.json --config private/alert-test.json` using a saved snapshot from that alias. Confirm a `disk_high` warning. Other findings may affect counts.
3. With the test subscriber ready, run the following once. This sends a real message if findings qualify and saves a normal history snapshot when collection succeeds.

```sh
systemd-run --user --wait --pipe --collect \
  --working-directory="$PWD" --property="EnvironmentFile=$PWD/private/ntfy.env" \
  /usr/bin/python3 audit.py check --host homelab-audit --batch --notify --config private/alert-test.json
```

4. Match the counts on the phone to the output. A warning-only run exits 1, which the temporary unit can report as a failure. Exit 3 requires investigation. An SSH failure can itself trigger a message, so also check that the capture succeeded.
5. Confirm the installed unit uses `private/config.json` and the intended notification topic. Run `systemctl --user daemon-reload`, test the installed service and verify the next scheduled capture. To turn delivery off, remove `--notify` and the EnvironmentFile line from the installed unit and reload.

Review the [service](../../examples/homelab-audit.service) and [timer](../../examples/homelab-audit.timer) together. Because the unit accepts exit 2, a CLI syntax error can also look successful to systemd. Test edited arguments interactively and verify that a fresh snapshot exists after a scheduled run.

[Home](../../README.md) · [Audit guide](../../AUDIT.md) · [Maintenance](../../UPDATES.md)
