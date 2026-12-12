"""Pure comparisons and health policies. No network or file access."""
from inventory import ALIAS, SHAPES, describe, matches

SEVERITY = {
    "info": ["first_run", "updates_changed", "reboot_changed", "port_closed", "service_added", "service_recovered", "container_added",
             "interface_changed", "os_changed", "kernel_changed", "hardware_changed",
             "mount_changed", "coverage_gap", "service_started"],
    "warning": ["port_opened", "service_removed", "service_stopped", "container_removed",
                "container_changed", "disk_growth", "firewall_changed", "disk_high",
                "memory_low", "reboot_pending", "probe_error", "expected_unknown"],
    "critical": ["service_failed", "expected_service", "expected_container", "dns_failed",
                 "ssh_failed", "firewall_disabled", "disk_full", "smart_failed"],
}
LEVELS = {code: level for level, codes in SEVERITY.items() for code in codes}
DEFAULTS = {"disk_warning": 80, "disk_critical": 95, "disk_growth": 10,
            "memory_min_mib": 512, "services": [], "containers": [], "dns": True,
            "retention": 0, "severity": {}, "probes": {}}
REQUIRED = {"memory", "filesystems", "services", "dns", "ssh", "reboot"}


def mode(cfg: dict, name: str) -> str:
    if name == "dns" and not cfg["dns"]:
        return "disabled"
    default = "required" if name in REQUIRED else "optional"
    if name == "docker" and cfg["containers"]:
        return "required"
    return cfg["probes"].get(name, default)



def policy(config: dict, alias: str) -> dict:
    hosts = config.get("hosts", {})
    if set(config) - {"hosts"} or not isinstance(hosts, dict):
        raise ValueError("expected a hosts object in config")
    selected = DEFAULTS.copy()
    for host, overrides in hosts.items():
        if not ALIAS.fullmatch(host) or not isinstance(overrides, dict) or overrides.keys() - DEFAULTS.keys():
            raise ValueError("invalid host or unknown setting")
        cfg = DEFAULTS | overrides
        for name in ("disk_warning", "disk_critical", "disk_growth", "memory_min_mib", "retention"):
            if not matches(cfg[name], int):
                raise ValueError(f"expected nonnegative integer for {name}")
        if not 0 < cfg["disk_warning"] < cfg["disk_critical"] <= 100 or not 1 <= cfg["disk_growth"] <= 100:
            raise ValueError("invalid disk thresholds")
        if not matches(cfg["services"], [str]) or not matches(cfg["containers"], [str]):
            raise ValueError("expected lists of service and container names")
        if not matches(cfg["dns"], bool) or not matches(cfg["severity"], {"*": str}):
            raise ValueError("invalid DNS or severity setting")
        if any(key not in LEVELS or level not in SEVERITY for key, level in cfg["severity"].items()):
            raise ValueError("invalid severity override")
        modes = cfg["probes"]
        if not matches(modes, {"*": str}) or any(
            key not in SHAPES or value not in ("required", "optional", "disabled")
            for key, value in modes.items()
        ):
            raise ValueError("invalid probe name or mode")
        if modes.get("ssh", "required") != "required":
            raise ValueError("SSH is required for collection")
        if cfg["containers"] and modes.get("docker", "required") != "required":
            raise ValueError("expected containers require Docker")
        if cfg["services"] and modes.get("services", "required") != "required":
            raise ValueError("expected services require the services probe")
        if not cfg["dns"] and modes.get("dns", "disabled") != "disabled":
            raise ValueError("conflicting DNS settings")
        if host == alias:
            selected = cfg
    return selected


def finding(cfg: dict, code: str, message: str) -> dict:
    return {"level": cfg["severity"].get(code, LEVELS[code]), "code": code, "message": message}


def comparable_rows(name: str, rows: list) -> dict:
    """Exclude elapsed time in container status and normalize unordered lists."""
    result = {}
    for row in rows:
        if name == "filesystems":
            result[row["mount"]] = row
        elif name == "interfaces":
            result[row["name"]] = row | {"addresses": sorted(row["addresses"])}
        else:
            stable = {key: row[key] for key in ("name", "image", "state")}
            result[row["name"]] = stable | {"ports": sorted(row["ports"])}
    return result


def changes(old: dict, new: dict, cfg: dict) -> list[dict]:
    if (old["host"], old["hostname"]) != (new["host"], new["hostname"]):
        raise ValueError("inventories refer to different hosts or aliases")
    if old["collected_at"] > new["collected_at"]:
        raise ValueError("expected the older inventory first")
    result = []

    def add(code: str, message: str) -> None:
        result.append(finding(cfg, code, message))

    def compare_sets(name: str, before: set, after: set, added: str, removed: str) -> None:
        for value in sorted(after - before):
            add(added, f"{value} added to {name}")
        for value in sorted(before - after):
            add(removed, f"{value} removed from {name}")

    for name in ("listeners", "installed_services", "services", "docker", "podman",
                 "interfaces", "filesystems", "firewall", "os", "kernel",
                 "architecture", "model", "processor", "modules", "disks", "updates", "reboot"):
        if mode(cfg, name) == "disabled":
            continue
        left, right = old["probes"][name], new["probes"][name]
        if left["status"] != "ok" or right["status"] != "ok":
            add("coverage_gap", f"Skipped {name} ({left['status']} → {right['status']})")
            continue
        before, after = left["data"], right["data"]
        if name == "updates":
            if set(before) != set(after):
                add("updates_changed", f"APT proposal changed ({len(before)} → {len(after)} packages)")
        elif name == "reboot":
            if before != after:
                add("reboot_changed", f"Reboot requested: {before} → {after}")
        elif name == "listeners":
            def sockets(rows: list) -> set:
                return {f"{row['protocol']} [{row['address']}]:{row['port']}" for row in rows}
            compare_sets(name, sockets(before), sockets(after), "port_opened", "port_closed")
        elif name == "installed_services":
            compare_sets(name, set(before), set(after), "service_added", "service_removed")
        elif name == "services":
            for unit in sorted(set(after["failed"]) - set(before["failed"])):
                add("service_failed", f"{unit} entered failed state")
            for unit in sorted(set(before["failed"]) & set(after["running"])):
                add("service_recovered", f"{unit} is running again")
            for unit in sorted(set(before["running"]) - set(after["running"]) - set(after["failed"])):
                add("service_stopped", f"{unit} left running state")
            for unit in sorted(set(after["running"]) - set(before["running"]) - set(before["failed"])):
                add("service_started", f"{unit} entered running state")
        elif name in ("docker", "podman", "interfaces", "filesystems"):
            previous = comparable_rows(name, before)
            current = comparable_rows(name, after)
            if name == "filesystems":
                compare_sets(name, set(previous), set(current), "mount_changed", "mount_changed")
            elif name == "interfaces":
                compare_sets(name, set(previous), set(current), "interface_changed", "interface_changed")
            else:
                compare_sets(name, set(previous), set(current), "container_added", "container_removed")
            for identity in sorted(previous.keys() & current.keys()):
                a, b = previous[identity], current[identity]
                if name == "filesystems":
                    if b["percent"] - a["percent"] >= cfg["disk_growth"]:
                        add("disk_growth", f"{identity} usage {a['percent']}% → {b['percent']}%")
                elif a != b:
                    code = "interface_changed" if name == "interfaces" else "container_changed"
                    add(code, f"{name} {describe(a)} → {describe(b)}")
        elif name == "firewall" and before != after:
            if before["state"] == "active" and after["state"] == "inactive":
                add("firewall_disabled", "UFW became inactive")
            else:
                add("firewall_changed", f"UFW configuration changed ({after['state']})")
        elif before != after:
            code = f"{name}_changed" if name in ("os", "kernel") else "hardware_changed"
            add(code, f"{name} {describe(before)} → {describe(after)}")
    return result


def health(doc: dict, cfg: dict) -> list[dict]:
    result = []

    def add(code: str, message: str) -> None:
        result.append(finding(cfg, code, message))

    for name, item in sorted(doc["probes"].items()):
        requirement = mode(cfg, name)
        if requirement == "disabled":
            continue
        if item["status"] != "ok":
            code = "coverage_gap"
            if requirement == "required":
                code = "probe_error" if item["status"] == "error" else "expected_unknown"
            add(code, f"{name} {item['status']} ({item['reason']})")
            continue
        data = item["data"]
        if name == "filesystems":
            for row in data:
                if row["percent"] >= cfg["disk_warning"]:
                    code = "disk_full" if row["percent"] >= cfg["disk_critical"] else "disk_high"
                    add(code, f"{row['mount']} is {row['percent']}% full")
        elif name == "memory" and data["available"] < cfg["memory_min_mib"] * 2**20:
            add("memory_low", f"{data['available'] // 2**20} MiB available")
        elif name == "services":
            for unit in data["failed"]:
                add("service_failed", f"{unit} is failed")
            for unit in sorted(set(cfg["services"]) - set(data["running"]) - set(data["failed"])):
                add("expected_service", f"{unit} is missing or not running")
        elif name == "docker":
            states = {row["name"]: row["state"] for row in data}
            for container in cfg["containers"]:
                state = states.get(container, "missing")
                if state != "running":
                    add("expected_container", f"{container} is {state}")
        elif name == "ssh" and not data:
            add("ssh_failed", "SSH connectivity check failed")
        elif name == "dns" and not data:
            add("dns_failed", "Local DNS probe failed")
        elif name == "reboot" and data:
            add("reboot_pending", "Ubuntu requests a reboot")
        elif name == "smart":
            for disk, passed in data.items():
                if passed is False:
                    add("smart_failed", f"{disk} failed its SMART health check")
                elif passed is None:
                    add("expected_unknown" if requirement == "required" else "coverage_gap",
                        f"SMART health unknown for {disk}")
    return result
