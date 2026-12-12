"""Inventory v1 validation, private storage and presentation."""
import json
import math
import os
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
LIMIT = 4 * 1024 * 1024
ALIAS = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")
STAMP = "%Y-%m-%dT%H:%M:%SZ"

# A list with one element describes an array. A tuple describes alternatives.
CONTAINERS = [{"name": str, "image": str, "state": str, "status": str, "ports": [str]}]
SHAPES = {
    "os": str, "kernel": str, "architecture": str, "model": str,
    "processor": {"model": str, "logical": int, "threads_per_core": int, "cores_per_socket": int},
    "modules": {"*": str}, "cpu_percent": float,
    "memory": {"total": int, "available": int, "swap_total": int, "swap_free": int},
    "uptime_seconds": int, "load": [float],
    "disks": [{"name": str, "type": str, "size": int, "fstype": (str, None),
               "mountpoint": (str, None)}],
    "filesystems": [{"mount": str, "size": int, "used": int, "available": int, "percent": int}],
    "interfaces": [{"name": str, "state": str, "addresses": [str], "speed_mbps": (int, None)}],
    "listeners": [{"protocol": str, "address": str, "port": int, "processes": [str]}],
    "services": {"running": [str], "failed": [str]}, "installed_services": [str],
    "timers": [str], "docker": CONTAINERS, "podman": CONTAINERS,
    "compose": [{"name": str, "status": str, "files": str}], "updates": [str],
    "firewall": {"state": str, "sha256": str}, "ssh_failures_24h": int,
    "smart": {"*": (bool, None)}, "reboot": bool, "dns": bool, "ssh": bool,
}


def matches(value: Any, shape: Any) -> bool:
    if isinstance(shape, tuple):
        return any(matches(value, item) for item in shape)
    if isinstance(shape, list):
        return isinstance(value, list) and all(matches(v, shape[0]) for v in value)
    if isinstance(shape, dict):
        if not isinstance(value, dict):
            return False
        if "*" in shape:
            return all(matches(k, str) and matches(v, shape["*"]) for k, v in value.items())
        return value.keys() == shape.keys() and all(matches(value[k], t) for k, t in shape.items())
    if shape is None:
        return value is None
    if shape is str:
        return isinstance(value, str) and 0 < len(value) <= 4096 and value.isprintable() and "```" not in value
    if shape is int:
        return type(value) is int and 0 <= value < 2**64
    if shape is float:
        return type(value) in (int, float) and 0 <= value < 2**64 and math.isfinite(value)
    return type(value) is shape


def unique_keys(items: list) -> dict:
    result = dict(items)
    if len(result) != len(items):
        raise ValueError("duplicate JSON key")
    return result


def decode(raw: bytes) -> dict:
    if len(raw) > LIMIT:
        raise ValueError("input exceeds 4 MiB")
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_keys)
    except (ValueError, RecursionError):
        raise ValueError("invalid JSON or duplicate keys") from None
    if not isinstance(value, dict):
        raise ValueError("expected JSON object")
    return value


def read_json(path: Path) -> dict:
    with path.open("rb") as stream:
        return decode(stream.read(LIMIT + 1))


def validate_probe(name: str, item: Any) -> None:
    if matches(item, {"status": str, "reason": str}) and item["status"] in ("unavailable", "error", "disabled"):
        return
    if not matches(item, {"status": str, "data": SHAPES[name]}) or item["status"] != "ok":
        raise ValueError(f"invalid probe: {name}")
    check_fields(name, item["data"])


def validate(doc: dict) -> dict:
    if set(doc) != {"version", "host", "hostname", "collected_at", "probes"}:
        raise ValueError("invalid inventory header")
    if type(doc["version"]) is not int or doc["version"] != 1:
        raise ValueError("unsupported inventory version")
    for key in ("host", "hostname"):
        if not matches(doc[key], str) or not ALIAS.fullmatch(doc[key]):
            raise ValueError("invalid inventory host")
    try:
        stamp = doc["collected_at"]
        if datetime.strptime(stamp, STAMP).strftime(STAMP) != stamp:
            raise ValueError
    except (ValueError, TypeError):
        raise ValueError("invalid UTC timestamp") from None
    probes = doc["probes"]
    if not isinstance(probes, dict) or probes.keys() != SHAPES.keys():
        raise ValueError("incomplete or unknown probe set")
    for name, item in probes.items():
        validate_probe(name, item)
    return doc


def check_fields(name: str, data: Any) -> None:
    if name in ("interfaces", "filesystems", "docker", "podman", "disks"):
        key = "mount" if name == "filesystems" else "name"
        if len({row[key] for row in data}) != len(data):
            raise ValueError(f"duplicate identity in {name}")
    if name == "services" and set(data["running"]) & set(data["failed"]):
        raise ValueError("conflicting service states")
    if name == "memory" and (not data["total"] or data["available"] > data["total"]
                             or data["swap_free"] > data["swap_total"]):
        raise ValueError("invalid memory sizes")
    if name == "listeners" and any(row["protocol"] not in ("tcp", "udp")
                                   or not 1 <= row["port"] <= 65535 for row in data):
        raise ValueError("invalid listener")
    if name == "firewall" and (data["state"] not in ("active", "inactive")
                               or not re.fullmatch("[a-f0-9]{64}", data["sha256"])):
        raise ValueError("invalid firewall")
    if name == "load" and len(data) != 3:
        raise ValueError("expected three load averages")
    if name == "cpu_percent" and data > 100:
        raise ValueError("invalid CPU utilization")
    if name == "filesystems" and not data:
        raise ValueError("empty filesystem table")


def load(path: Path) -> dict:
    return validate(read_json(path))


def as_json(value: Any) -> str:
    return json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n"


def describe(data: Any) -> str:
    if isinstance(data, dict):
        return "  ".join(f"{key}={describe(value)}" for key, value in sorted(data.items()))
    if isinstance(data, list):
        return ", ".join(map(describe, data)) or "(none)"
    return "unknown" if data is None else str(data)


def markdown(doc: dict) -> str:
    lines = ["# Homelab server inventory", "",
             f"Collected on {doc['collected_at']} from {doc['hostname']} via {doc['host']}."]
    for name in SHAPES:
        item = doc["probes"][name]
        lines.extend(["", "## " + name.replace("_", " ").title(), "", "```text"])
        if item["status"] != "ok":
            lines.append(item["status"] + " - " + item["reason"])
        else:
            value = item["data"]
            if name == "memory":
                for label, total, free in [("RAM", value["total"], value["available"]),
                                           ("Swap", value["swap_total"], value["swap_free"])]:
                    lines.append(f"{label}  {(total-free)/2**30:.2f} GiB used  "
                                 f"{free/2**30:.2f} GiB available  {total/2**30:.2f} GiB total")
            elif name == "filesystems":
                for row in value:
                    lines.append(f"{row['mount']}  {row['percent']}% used  "
                                 f"{row['used']/2**30:.2f} GiB used  "
                                 f"{row['available']/2**30:.2f} GiB available  "
                                 f"{row['size']/2**30:.2f} GiB total")
            elif name == "services":
                for state in ("running", "failed"):
                    lines.append(state.title())
                    lines.extend(value[state] or ["(none)"])
            elif isinstance(value, list):
                lines.extend(map(describe, value) if value else ["(none)"])
            elif isinstance(value, dict):
                lines.extend(f"{key}: {describe(v)}" for key, v in sorted(value.items()))
            else:
                lines.append(describe(value))
        lines.append("```")
    lines.extend(["", "## Notes to fill in", "", "- What I use this server for:",
                  "- Where I keep the data I care about:",
                  "- Where backups go and when I last tested a restore:",
                  "- Setup decisions I remember:", ""])
    return "\n".join(lines)


def save(doc: dict, fmt: str, folder: Path = ROOT) -> list[Path]:
    """Stage files privately. Publish JSON last, as the automation commit point."""
    formats = ("md", "json") if fmt == "both" else (fmt,)
    staged = {}
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    base = f"inventory-{stamp}-{doc['host']}-{os.urandom(4).hex()}"
    try:
        for ext in formats:
            content = as_json(doc) if ext == "json" else markdown(doc)
            if ext == "json" and len(content.encode()) > LIMIT:
                raise ValueError("inventory exceeds size limit")
            with tempfile.NamedTemporaryFile(dir=folder, prefix=".inventory.", mode="w",
                                             encoding="utf-8", delete=False) as tmp:
                staged[folder / f"{base}.{ext}"] = Path(tmp.name)
                tmp.write(content)
        for output, temp in staged.items():
            temp.replace(output)
        return list(staged)
    finally:
        for temp in staged.values():
            temp.unlink(missing_ok=True)
