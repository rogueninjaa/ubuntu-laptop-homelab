"""Read-only Linux probes. Sent to the server on stdin, with no project imports."""
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Callable


class Unavailable(Exception):
    """The host cannot provide a measurement to this account."""


def command(*args: str, timeout: int = 8) -> str:
    # Never send stderr, raw authentication logs or environment variables back.
    result = subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True,
                            text=True, errors="replace", timeout=timeout)
    errors = result.stderr.lower()
    if any(word in errors for word in ("permission denied", "access denied", "must be root", "need to be root",
                                       "insufficient permissions", "not seeing messages",
                                       "not seeing all messages", "operation not permitted")):
        raise PermissionError
    result.check_returncode()
    return result.stdout


def measure(probe: Callable[[], Any]) -> dict:
    try:
        return {"status": "ok", "data": probe()}
    except PermissionError:
        return {"status": "unavailable", "reason": "permission denied"}
    except FileNotFoundError:
        return {"status": "unavailable", "reason": "missing command or system file"}
    except Unavailable:
        return {"status": "unavailable", "reason": "no accessible data"}
    except subprocess.TimeoutExpired:
        return {"status": "error", "reason": "command timed out"}
    except subprocess.CalledProcessError as exc:
        return {"status": "error", "reason": f"command exited {exc.returncode}"}
    except (OSError, ValueError, IndexError, KeyError, TypeError, AttributeError, ZeroDivisionError):
        return {"status": "error", "reason": "invalid or unreadable output"}


def cpu_ticks() -> tuple[int, int]:
    values = list(map(int, Path("/proc/stat").read_text().splitlines()[0].split()[1:9]))
    return sum(values), values[3] + values[4]


def cpu_usage() -> float:
    total, idle = cpu_ticks()
    time.sleep(1)
    end, resting = cpu_ticks()
    return round(100 * (1 - (resting - idle) / (end - total)), 2)


def memory() -> dict:
    fields = {}
    for line in Path("/proc/meminfo").read_text().splitlines():
        name, value = line.split(":", 1)
        fields[name] = int(value.split()[0]) * 1024
    return {"total": fields["MemTotal"], "available": fields["MemAvailable"],
            "swap_total": fields["SwapTotal"], "swap_free": fields["SwapFree"]}


def processor() -> dict:
    rows = json.loads(command("lscpu", "-J"))["lscpu"]
    fields = {item["field"].rstrip(":"): item["data"] for item in rows}
    return {"model": fields["Model name"], "logical": os.cpu_count(),
            "threads_per_core": int(fields["Thread(s) per core"]),
            "cores_per_socket": int(fields["Core(s) per socket"])}


def modules() -> dict:
    values = {}
    output = command("udevadm", "info", "--query=property", "--path=/sys/class/dmi/id")
    for line in output.splitlines():
        key, _, value = line.partition("=")
        if re.fullmatch(r"MEMORY_DEVICE_\d+_(SIZE|TYPE|SPEED_MTS|CONFIGURED_SPEED_MTS|FORM_FACTOR|LOCATOR)", key):
            values[key] = value
    if not values:
        raise Unavailable
    return values


def disks() -> list:
    rows = json.loads(command("lsblk", "-Jb", "--list", "-e", "7", "-o",
                              "NAME,TYPE,SIZE,FSTYPE,MOUNTPOINT"))["blockdevices"]
    return sorted(rows, key=lambda row: row["name"])


def filesystems() -> list:
    output = command("df", "-B1", "-x", "tmpfs", "-x", "devtmpfs", "-x", "squashfs",
                     "--output=size,used,avail,pcent,target")
    rows = []
    for line in output.splitlines()[1:]:
        size, used, free, percent, mount = line.split(None, 4)
        rows.append({"mount": mount, "size": int(size), "used": int(used),
                     "available": max(0, int(free)), "percent": int(percent.rstrip("%"))})
    if not rows:
        raise ValueError
    return rows


def interfaces() -> list:
    rows = []
    for item in json.loads(command("ip", "-j", "address", "show")):
        name = item["ifname"]
        try:
            speed = int(Path("/sys/class/net", name, "speed").read_text())
        except (ValueError, OSError):
            speed = -1
        addresses = [f"{addr['local']}/{addr['prefixlen']}" for addr in item["addr_info"]]
        rows.append({"name": name, "state": item["operstate"], "addresses": sorted(addresses),
                     "speed_mbps": speed if speed > 0 else None})
    return rows


def listeners() -> list:
    rows = []
    for line in command("ss", "-Hlnutp").splitlines():
        fields = line.split(None, 6)
        address, port = fields[4].rsplit(":", 1)
        processes = sorted(set(re.findall(r'\("([^"]+)"', fields[6]))) if len(fields) > 6 else []
        rows.append({"protocol": fields[0], "address": address.strip("[]"),
                     "port": int(port), "processes": processes})
    return rows


def services() -> dict:
    units = json.loads(command("systemctl", "list-units", "--type=service", "--all",
                               "--no-pager", "--output=json"))
    running = sorted(row["unit"] for row in units if row["sub"] == "running")
    failed = sorted(row["unit"] for row in units if row["active"] == "failed")
    return {"running": running, "failed": failed}


def installed_services() -> list:
    rows = json.loads(command("systemctl", "list-unit-files", "--type=service",
                              "--no-pager", "--output=json"))
    return sorted({row["unit_file"] for row in rows})


def timers() -> list:
    return command("systemctl", "list-timers", "--all", "--no-pager", "--no-legend").splitlines()


def containers(engine: str) -> list:
    # Select fields explicitly. A container's command or labels can contain credentials.
    template = "|".join("{{." + field + "}}" for field in ("Names", "Image", "State", "Status", "Ports"))
    rows = []
    for line in command(engine, "ps", "-a", "--format", template).splitlines():
        name, image, state, status, ports = line.split("|")
        rows.append({"name": name, "image": image, "state": state.lower(), "status": status,
                     "ports": sorted(ports.split(", ")) if ports else []})
    return rows


def compose() -> list:
    projects = json.loads(command("docker", "compose", "ls", "--all", "--format", "json"))
    return [{"name": row["Name"], "status": row["Status"], "files": row["ConfigFiles"]}
            for row in projects]


def updates() -> list:
    output = command("apt-get", "--simulate", "-o", "Debug::NoLocking=1",
                     "dist-upgrade", timeout=30)
    return sorted(line.split()[1] for line in output.splitlines() if line.startswith("Inst "))


def firewall() -> dict:
    output = command("ufw", "status", "verbose")
    status = output.splitlines()[0].removeprefix("Status: ").strip()
    if status not in ("active", "inactive"):
        raise ValueError
    rules = "\n".join(line.split("#", 1)[0].strip() for line in output.splitlines())
    return {"state": status, "sha256": hashlib.sha256(rules.encode()).hexdigest()}


def ssh_failures() -> int:
    # Limit journal reads on small hosts. Count matching messages on the server.
    output = command("journalctl", "--since=-24h", "--unit=ssh.service", "-n", "5000",
                     "--no-pager", "--output=cat")
    if not output.strip() or output.strip() == "-- No entries --":
        raise Unavailable
    return sum(bool(re.match(r"Failed (password|publickey|keyboard-interactive)", line))
               for line in output.splitlines())


def disk_health() -> dict:
    health = {}
    for row in disks():
        name = row["name"]
        if row["type"] != "disk" or not re.fullmatch(r"[\w.-]+", name):
            continue
        # smartctl exit status is a bitmask. A failing disk may return valid JSON.
        result = subprocess.run(["smartctl", "-j", "-H", "/dev/" + name],
                                stdin=subprocess.DEVNULL, capture_output=True, timeout=8)
        data = json.loads(result.stdout)
        passed = data.get("smart_status", {}).get("passed")
        if passed is None and result.returncode & 5:
            raise ValueError
        health[name] = passed
    if not any(value is not None for value in health.values()):
        raise Unavailable
    return health


def dns() -> bool:
    try:
        answer = command("dig", "@127.0.0.1", "example.org.", "A", "+short", "+tries=1", "+time=2")
    except subprocess.CalledProcessError as exc:
        if exc.returncode == 9:  # dig received no response from the server.
            return False
        raise
    return any(re.fullmatch(r"(?:\d+\.){3}\d+", line) and line != "0.0.0.0"
               for line in answer.splitlines())


def collect(disabled: tuple[str, ...] = ()) -> dict:
    os.environ.update(LC_ALL="C", SYSTEMD_COLORS="0", SYSTEMD_PAGER="cat")
    probes = {
        "os": lambda: platform.freedesktop_os_release()["PRETTY_NAME"],
        "kernel": platform.release, "architecture": platform.machine,
        "model": lambda: Path("/sys/class/dmi/id/product_name").read_text().strip(),
        "processor": processor, "modules": modules, "cpu_percent": cpu_usage,
        "memory": memory, "uptime_seconds": lambda: int(float(Path("/proc/uptime").read_text().split()[0])),
        "load": lambda: list(os.getloadavg()), "disks": disks, "filesystems": filesystems,
        "interfaces": interfaces, "listeners": listeners, "services": services,
        "installed_services": installed_services, "timers": timers,
        "docker": lambda: containers("docker"), "compose": compose,
        "podman": lambda: containers("podman"), "updates": updates,
        "firewall": firewall, "ssh_failures_24h": ssh_failures,
        "smart": disk_health, "reboot": lambda: Path("/run/reboot-required").exists(),
        "dns": dns,
    }
    readings = {}
    for name, function in probes.items():
        if name in disabled:
            readings[name] = {"status": "disabled", "reason": "disabled by policy"}
        else:
            readings[name] = measure(function)
    return {"hostname": platform.node(), "probes": readings}


if __name__ == "__main__":
    print(json.dumps(collect(tuple(sys.argv[1:])), allow_nan=False))
