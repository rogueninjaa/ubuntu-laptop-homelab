#!/usr/bin/env python3
"""Local CLI. Only probe.py crosses the SSH connection."""
import argparse
import fcntl
import http.client
import os
import re
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from threading import Timer
from urllib.parse import urlsplit

import inventory
import rules


class ConnectionFailure(Exception):
    """SSH returned a transport or authentication failure."""


def collect(host: str, cfg: dict, batch: bool = False) -> dict:
    if not inventory.ALIAS.fullmatch(host):
        raise ValueError("expected an SSH alias")
    args = ["ssh", "-T", "-F", str(Path.home() / ".ssh/config"),
            "-o", "ClearAllForwardings=yes", "-o", "ForwardAgent=no",
            "-o", "ForwardX11=no", "-o", "StrictHostKeyChecking=yes",
            "-o", "UpdateHostKeys=no", "-o", "ControlPath=none", "-o", "ConnectTimeout=10"]
    if batch:
        args += ["-o", "BatchMode=yes"]
    # Only fixed schema names cross the remote shell boundary.
    disabled = [name for name in inventory.SHAPES if rules.mode(cfg, name) == "disabled"]
    args += ["--", host, "python3 -I -B -", *disabled]
    ssh_env = {key: value for key, value in os.environ.items() if not key.startswith("NTFY_")}
    with (inventory.ROOT / "probe.py").open("rb") as source:
        with subprocess.Popen(args, env=ssh_env, stdin=source, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL) as proc:
            timer = Timer(120, proc.kill)
            timer.start()
            try:
                raw = proc.stdout.read(inventory.LIMIT + 1)
                if len(raw) > inventory.LIMIT:
                    proc.kill()
                    raise ValueError("oversized SSH response")
                status = proc.wait()
            finally:
                timer.cancel()
    if status == 255 or status < 0:
        raise ConnectionFailure
    if status:
        raise ValueError("remote collector failed; check Python 3.10+ and the remote shell")
    remote = inventory.decode(raw)
    if set(remote) != {"hostname", "probes"}:
        raise ValueError("unexpected SSH response")
    probes = remote["probes"]
    if not isinstance(probes, dict) or set(probes) != inventory.SHAPES.keys() - {"ssh"}:
        raise ValueError("incomplete SSH response")
    # A malformed optional reading must not invalidate other independent probes.
    for name, item in probes.items():
        try:
            inventory.validate_probe(name, item)
        except ValueError:
            probes[name] = {"status": "error", "reason": "unexpected probe output"}
    probes["ssh"] = {"status": "ok", "data": True}
    return inventory.validate({"version": 1, "host": host,
                               "collected_at": datetime.now(timezone.utc).strftime(inventory.STAMP),
                               **remote})


def notify(counts: Counter) -> None:
    """Publish only aggregate counts. Direct HTTPS avoids forwarding credentials on redirects."""
    try:
        url = urlsplit(os.environ.get("NTFY_URL", ""))
        token = os.environ.get("NTFY_TOKEN")
        if (url.scheme != "https" or not url.hostname or url.username is not None or
                url.query or url.fragment or not re.fullmatch(r"/[A-Za-z0-9_-]+", url.path)):
            raise ValueError
        headers = {"Authorization": "Bearer " + token} if token else {}
        body = f"Homelab audit: {counts['critical']} critical, {counts['warning']} warning."
        connection = http.client.HTTPSConnection(url.hostname, url.port, timeout=8)
        try:
            connection.request("POST", url.path, body=body, headers=headers)
            if not 200 <= connection.getresponse().status < 300:
                raise ValueError
        finally:
            connection.close()
    except (ValueError, OSError, http.client.HTTPException):
        raise ValueError("notification failed; check private ntfy settings") from None


def emit(args: argparse.Namespace, host: str, groups: dict, stamp: str | None) -> int:
    counts = Counter(item["level"] for group in groups.values() for item in group)
    if args.json:
        print(inventory.as_json({"host": host, "collected_at": stamp, **groups}), end="")
    else:
        print(f"{host}  {stamp or 'collection failed'}")
        for name, items in groups.items():
            print(f"\n{name.upper()}")
            for item in items:
                print(f"[{item['level']}] {item['code']}  {item['message']}")
            if not items:
                print("No findings.")
    if getattr(args, "notify", False) and (counts["critical"] or counts["warning"]):
        notify(counts)
    if counts["critical"]:
        return 2
    return 1 if counts["warning"] else 0


def check(args: argparse.Namespace, cfg: dict) -> int:
    host = args.host
    if args.prune and cfg["retention"] < 2:
        raise ValueError("set retention to at least 2 before pruning")
    folder = inventory.ROOT / "private" / "history" / host
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (folder / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        pattern = re.compile(r"inventory-\d{8}T\d{12}Z-" + re.escape(host) + r"-[a-f0-9]{8}\.json")
        history = sorted(path for path in folder.iterdir()
                         if pattern.fullmatch(path.name) and not path.is_symlink() and path.is_file())
        baseline = args.baseline or (history[-1] if history else None)
        old = inventory.load(baseline) if baseline else None
        if old and old["host"] != host:
            raise ValueError("baseline alias differs from requested alias")
        try:
            doc = collect(host, cfg, args.batch)
        except ConnectionFailure:
            issue = rules.finding(cfg, "ssh_failed", "SSH failed or timed out; check login and host key")
            emit(args, host, {"health": [issue]}, None)
            return 3
        groups = {"health": rules.health(doc, cfg)}
        if old:
            groups["changes"] = rules.changes(old, doc, cfg)
        else:
            groups["changes"] = [rules.finding(cfg, "first_run", "No previous check available")]
        history.extend(inventory.save(doc, "json", folder))
        if args.prune:
            keep = cfg["retention"]
            for path in history[:-keep]:
                if args.baseline and path.samefile(args.baseline):
                    continue
                path.unlink()
    return emit(args, host, groups, doc["collected_at"])


def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    commands = parser.add_subparsers(dest="action", required=True)
    capture = commands.add_parser("collect", help="save a private, timestamped snapshot")
    capture.add_argument("host", nargs="?", default="myserver")
    capture.add_argument("--config", type=Path)
    capture.add_argument("--format", choices=("md", "json", "both"), default="md")
    report = commands.add_parser("report", help="render a validated JSON snapshot as Markdown")
    report.add_argument("file", type=Path)
    for action in ("diff", "health", "check"):
        cmd = commands.add_parser(action, allow_abbrev=False)
        cmd.add_argument("--json", action="store_true", help="emit JSON findings")
        cmd.add_argument("--config", type=Path, help="local per-alias settings")
        if action == "diff":
            cmd.add_argument("old", type=Path)
        if action == "check":
            cmd.add_argument("--host", required=True)
            cmd.add_argument("--baseline", type=Path, help="compare against this approved JSON file")
            cmd.add_argument("--batch", action="store_true", help="disable SSH prompts")
            cmd.add_argument("--notify", action="store_true", help="send counts to NTFY_URL")
            cmd.add_argument("--prune", action="store_true", help="apply configured history retention")
        else:
            cmd.add_argument("file", type=Path)
    return parser.parse_args()


def main() -> int:
    os.umask(0o077)
    args = arguments()
    if args.action == "report":
        print(inventory.markdown(inventory.load(args.file)), end="")
        return 0
    local = inventory.ROOT / "private" / "config.json"
    config = inventory.read_json(args.config or local) if args.config or local.exists() else {}
    if args.action == "collect":
        cfg = rules.policy(config, args.host)
        for path in inventory.save(collect(args.host, cfg), args.format):
            print(f"Inventory saved to {path}")
        return 0
    if args.action == "check":
        if not inventory.ALIAS.fullmatch(args.host):
            raise ValueError("expected an SSH alias")
        return check(args, rules.policy(config, args.host))
    doc = inventory.load(args.file)
    cfg = rules.policy(config, doc["host"])
    if args.action == "diff":
        groups = {"changes": rules.changes(inventory.load(args.old), doc, cfg)}
    else:
        groups = {"health": rules.health(doc, cfg)}
    return emit(args, doc["host"], groups, doc["collected_at"])


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ConnectionFailure:
        print("SSH failed or timed out. Verify the alias, credentials and known host key.", file=sys.stderr)
        sys.exit(3)
    except (ValueError, OSError) as error:
        message = str(error) if isinstance(error, ValueError) else error.strerror
        print("Audit error:", message, file=sys.stderr)
        sys.exit(3)
