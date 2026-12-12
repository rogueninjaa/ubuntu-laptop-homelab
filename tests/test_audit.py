"""Offline policy and entry-point tests. The example network is fictional."""
import copy
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import audit
import inventory
import probe
import rules

ROOT = inventory.ROOT
EXAMPLES = ROOT / "examples"


def codes(items):
    return {item["code"] for item in items}


class PolicyTests(unittest.TestCase):
    def setUp(self):
        self.old = inventory.load(EXAMPLES / "before.json")
        self.new = copy.deepcopy(self.old)
        self.p = self.new["probes"]
        self.cfg = rules.policy(inventory.read_json(EXAMPLES / "config.json"), "demo")

    def diff(self):
        return rules.changes(self.old, inventory.validate(self.new), self.cfg)

    def test_examples(self):
        self.new = inventory.load(EXAMPLES / "after.json")
        self.assertEqual(codes(self.diff()), {"service_failed", "container_changed",
                                             "port_opened", "disk_growth", "reboot_changed"})
        self.assertEqual(codes(rules.health(self.new, self.cfg)),
                         {"disk_high", "service_failed", "expected_container",
                          "coverage_gap", "reboot_pending"})

    def test_ignore_utilization_and_process_visibility(self):
        self.p["memory"]["data"]["available"] = 10
        self.p["cpu_percent"]["data"] = 99
        self.p["listeners"]["data"][0]["processes"] = ["sshd"]
        self.p["uptime_seconds"]["data"] = 50000
        self.p["docker"]["data"][0]["status"] = "Up 2 hours"
        self.assertFalse(self.diff())
        self.assertEqual(codes(rules.health(self.new, self.cfg)), {"memory_low"})

    def test_disk_boundary_and_severity(self):
        self.p["filesystems"]["data"][0]["percent"] = 70
        self.cfg["severity"] = {"disk_growth": "critical"}
        self.assertEqual(self.diff()[0]["level"], "critical")
        self.p["filesystems"]["data"][0]["percent"] = 69
        self.assertFalse(self.diff())
        self.p["filesystems"]["data"][0]["percent"] = 95
        self.assertEqual(codes(rules.health(self.new, self.cfg)), {"disk_full"})

    def test_configuration_changes(self):
        self.p["os"]["data"] = "Example OS"
        self.p["kernel"]["data"] = "2"
        self.p["modules"]["data"]["MEMORY_DEVICE_0_SIZE"] = "8589934592"
        self.p["interfaces"]["data"][0]["speed_mbps"] = 100
        self.p["firewall"]["data"]["state"] = "inactive"
        self.p["installed_services"]["data"] = ["test.service"]
        self.p["listeners"]["data"][0]["protocol"] = "udp"
        self.p["docker"]["data"][0]["name"] = "app"
        self.assertEqual(codes(self.diff()), {"os_changed", "kernel_changed", "hardware_changed",
                         "interface_changed", "firewall_disabled", "service_added", "service_removed",
                         "port_opened", "port_closed", "container_added", "container_removed"})

    def test_missing_data_is_never_removal(self):
        for name in ("services", "docker", "listeners", "firewall"):
            self.p[name] = {"status": "unavailable", "reason": "permission denied"}
        self.assertEqual(codes(self.diff()), {"coverage_gap"})
        self.assertEqual(codes(rules.health(self.new, self.cfg)), {"expected_unknown", "coverage_gap"})

    def test_unexpected_stops_and_connectivity(self):
        self.p["docker"]["data"] = []
        self.p["services"]["data"]["running"] = []
        self.p["ssh"]["data"] = False
        self.p["dns"]["data"] = False
        self.p["smart"]["data"]["vda"] = False
        self.assertEqual(codes(rules.health(self.new, self.cfg)),
                         {"expected_container", "expected_service", "ssh_failed", "dns_failed", "smart_failed"})
        cfg = rules.policy({"hosts": {"other": {"dns": False}}}, "other")
        self.assertEqual(codes(rules.health(self.new, cfg)), {"ssh_failed", "smart_failed"})

    def test_probe_modes(self):
        for name in ("docker", "smart", "podman"):
            self.p[name] = {"status": "error", "reason": "test"}
        self.cfg = rules.policy({"hosts": {"demo": {"probes": {
            "docker": "optional", "smart": "required", "podman": "disabled"}}}}, "demo")
        items = rules.health(self.new, self.cfg)
        self.assertEqual([(i["level"], i["code"]) for i in items],
                         [("info", "coverage_gap"), ("warning", "probe_error")])
        self.assertFalse(any("podman" in i["message"] for i in self.diff()))
        self.p["smart"] = {"status": "ok", "data": {"vda": False}}
        self.assertIn("smart_failed", codes(rules.health(self.new, rules.DEFAULTS)))

    def test_maintenance_diff(self):
        self.p["updates"]["data"] = ["one"]
        self.assertEqual(codes(self.diff()), {"updates_changed"})
        self.p["updates"]["data"] = []
        self.assertFalse(self.diff())

    def test_policy_rejects_inconsistent_probes(self):
        for cfg in ({"probes": {"bad": "optional"}}, {"probes": {"ssh": "disabled"}},
                    {"probes": {"docker": "disabled"}, "containers": ["app"]},
                    {"probes": {"podman": "bogus"}}):
            with self.assertRaises(ValueError):
                rules.policy({"hosts": {"demo": cfg}}, "demo")

    def test_malformed_and_untrusted(self):
        for value in (True, "80", -1, 65536, None, float("nan")):
            self.p["listeners"]["data"][0]["port"] = value
            with self.assertRaises(ValueError):
                inventory.validate(self.new)
        for raw in (b"{", b"[]", b'{"x":1,"x":2}', b"[" * 2000, b" " * (inventory.LIMIT + 1)):
            with self.assertRaises(ValueError):
                inventory.decode(raw)
        for key, value in (("hostname", "x\nmalicious"), ("version", True),
                           ("host", "../path"), ("probes", {}), ("collected_at", "yesterday")):
            with self.assertRaises(ValueError):
                inventory.validate(self.old | {key: value})

    def test_mismatched_hosts_and_timestamps(self):
        for key, value in (("host", "other"), ("hostname", "other"), ("collected_at", "2020-01-01T00:00:00Z")):
            with self.assertRaises(ValueError):
                rules.changes(self.old, self.new | {key: value}, self.cfg)

    def test_invalid_config(self):
        for settings in ({"services": "ssh"}, {"severity": {"oops": "info"}},
                         {"disk_warning": 95}, {"retention": -1}, {"dns": 1}, {"token": "unused"}):
            with self.assertRaises(ValueError):
                rules.policy({"hosts": {"demo": settings}}, "demo")


class ProbeTests(unittest.TestCase):
    def test_full_probe_contract_with_simulated_linux(self):
        samples = {
            "lscpu": json.dumps({"lscpu": [{"field": key + ":", "data": value} for key, value in
                                [("Model name", "Example"), ("Thread(s) per core", "1"),
                                 ("Core(s) per socket", "2")]]}),
            "lsblk": '{"blockdevices":[{"name":"vda","type":"disk","size":4096,"fstype":null,"mountpoint":null}]}',
            "udevadm": "MEMORY_DEVICE_0_SIZE=4294967296\nMEMORY_DEVICE_0_SERIAL_NUMBER=private",
            "df": "Size Used Avail Use% Mounted on\n4096 2048 2048 50% /",
            "ss": "udp UNCONN 0 0 127.0.0.1:53 0.0.0.0:*",
            "ip": '[{"ifname":"eth0","operstate":"UP","addr_info":[]}]',
            "list-units": '[{"unit":"ssh.service","sub":"running","active":"active"}]',
            "list-unit-files": '[{"unit_file":"ssh.service"}]',
            "list-timers": "example.timer",
            "ps": "web|image|running|Up 3 hours|127.0.0.1:8080->80/tcp",
            "compose": "[]", "apt-get": "Inst demo (1.2)",
            "ufw": "Status: active", "journalctl": "Accepted publickey for private",
            "dig": "192.0.2.30",
        }

        def fake_command(name, *args, **kwargs):
            if name in ("systemctl", "docker", "podman"):
                name = args[0]
            return samples[name]

        def read_system_file(path):
            return {"/proc/meminfo": "MemTotal: 100 kB\nMemAvailable: 50 kB\nSwapTotal: 0 kB\nSwapFree: 0 kB",
                    "/proc/uptime": "42.1 20", "/sys/class/dmi/id/product_name": "Lab",
                    "/sys/class/net/eth0/speed": "1000"}[str(path)]

        with patch.dict(os.environ), patch("probe.command", fake_command), \
                patch("probe.cpu_ticks", side_effect=[(100, 20), (200, 95)]), \
                patch("probe.time.sleep"), patch("probe.platform.node", return_value="demo"), \
                patch("probe.platform.freedesktop_os_release", return_value={"PRETTY_NAME": "Demo"}), \
                patch.object(Path, "read_text", read_system_file), patch.object(Path, "exists", return_value=False), \
                patch("probe.subprocess.run", side_effect=FileNotFoundError):
            result = probe.collect()
        result["probes"]["ssh"] = {"status": "ok", "data": True}
        doc = inventory.validate({"host": "demo", "collected_at": "2026-01-01T00:00:00Z",
                                  "version": 1, **result})
        self.assertEqual(doc["probes"]["cpu_percent"]["data"], 25)
        self.assertEqual(doc["probes"]["smart"]["status"], "unavailable")
        self.assertNotIn("private", inventory.as_json(doc))
        self.assertEqual(codes(rules.health(doc, rules.DEFAULTS)), {"coverage_gap", "memory_low"})

    def test_disabled_probes_never_run(self):
        disabled = tuple(inventory.SHAPES.keys() - {"ssh"})
        with patch.dict(os.environ), patch("probe.measure") as measure:
            result = probe.collect(disabled)
        measure.assert_not_called()
        self.assertEqual(result["probes"]["podman"]["status"], "disabled")

    def test_denied_and_missing_commands(self):
        with patch("probe.subprocess.run", side_effect=FileNotFoundError):
            self.assertEqual(probe.measure(probe.firewall)["status"], "unavailable")
        result = subprocess.CompletedProcess([], 1, "", "permission denied: private details")
        with patch("probe.subprocess.run", return_value=result):
            self.assertEqual(probe.measure(probe.firewall),
                             {"status": "unavailable", "reason": "permission denied"})
        with patch("probe.command", side_effect=subprocess.TimeoutExpired("cmd", 1)):
            self.assertEqual(probe.measure(probe.firewall)["status"], "error")

    def test_listener_and_container_formats(self):
        with patch("probe.command", return_value='tcp LISTEN 0 128 [::]:22 [::]:* users:(("sshd",pid=2,fd=3))\n'):
            self.assertEqual(probe.listeners(), [{"protocol": "tcp", "address": "::",
                                                  "port": 22, "processes": ["sshd"]}])
        with patch("probe.command", return_value="web|app:v1|exited|Exited (0) 1 hour ago|\n"):
            self.assertEqual(probe.containers("docker")[0]["ports"], [])

    def test_aggregate_only(self):
        with patch("probe.command", return_value="Failed password for example\nAccepted publickey\n"):
            self.assertEqual(probe.ssh_failures(), 1)
        with patch("probe.command", return_value="Status: active\n22 ALLOW 192.0.2.12"):
            self.assertNotIn("192.0.2.12", str(probe.firewall()))

    def test_no_dns_response(self):
        with patch("probe.command", side_effect=subprocess.CalledProcessError(9, "dig")):
            self.assertEqual(probe.measure(probe.dns), {"status": "ok", "data": False})

    def test_smart_health_bit(self):
        result = subprocess.CompletedProcess([], 8, b'{"smart_status":{"passed":false}}')
        with patch("probe.disks", return_value=[{"type": "disk", "name": "sda"}]), \
                patch("probe.subprocess.run", return_value=result):
            self.assertEqual(probe.disk_health(), {"sda": False})


class CliTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.cwd = Path(temp.name)
        for file in ("audit.py", "collect.sh", "inventory.py", "rules.py", "probe.py"):
            shutil.copy(ROOT / file, self.cwd)
        self.doc = inventory.load(EXAMPLES / "before.json")
        remote = {"hostname": self.doc["hostname"], "probes": self.doc["probes"].copy()}
        del remote["probes"]["ssh"]
        (self.cwd / "response").write_text(json.dumps(remote))
        fake = self.cwd / "ssh"
        fake.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > args\ncat response\nexit "${FAKE_STATUS:-0}"\n')
        fake.chmod(0o700)

    def cli(self, *args, status=0):
        env = {"PATH": str(self.cwd) + os.pathsep + os.environ["PATH"], "HOME": str(self.cwd),
               "FAKE_STATUS": str(status)}
        return subprocess.run(args, cwd=self.cwd, env=env, capture_output=True, text=True, timeout=10)

    def test_shell_compatibility_and_protections(self):
        self.assertEqual(self.cli("sh", "collect.sh").returncode, 0)
        self.assertEqual(len(list(self.cwd.glob("inventory-*.md"))), 1)
        flags = (self.cwd / "args").read_text().splitlines()
        for arg in ("myserver", "StrictHostKeyChecking=yes", "ForwardAgent=no", "ClearAllForwardings=yes"):
            self.assertIn(arg, flags)
        result = self.cli("./collect.sh", "demo", "--format", "both")
        self.assertEqual(result.returncode, 0, result.stderr)
        path, = self.cwd.glob("inventory-*.json")
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(inventory.load(path)["host"], "demo")
        self.assertEqual(path.with_suffix(".md").read_text(), self.cli("python3", "audit.py", "report", path).stdout)

    def test_ssh_failure_and_invalid_alias(self):
        for host in ("../bad", "bad;command", "-oProxyCommand=bad"):
            self.assertNotEqual(self.cli("./collect.sh", host).returncode, 0)
        self.assertFalse((self.cwd / "args").exists())
        result = self.cli("python3", "audit.py", "check", "--host", "demo", "--batch", "--json", status=255)
        self.assertEqual(result.returncode, 3)
        self.assertEqual(codes(json.loads(result.stdout)["health"]), {"ssh_failed"})
        self.assertIn("BatchMode=yes", (self.cwd / "args").read_text())
        self.assertFalse(list(self.cwd.rglob("inventory-*")))

    def test_local_policy_used_for_both_entry_points(self):
        private = self.cwd / "private"
        private.mkdir()
        (private / "config.json").write_text('{"hosts":{"demo":{"probes":{"podman":"disabled"}}}}')
        response = self.cwd / "response"
        sample = json.loads(response.read_text())
        sample["probes"]["podman"] = {"status": "disabled", "reason": "disabled by policy"}
        response.write_text(json.dumps(sample))
        for args in (("./collect.sh", "demo"), ("python3", "audit.py", "check", "--host", "demo")):
            result = self.cli(*args)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("podman", (self.cwd / "args").read_text().splitlines())

    def test_invalid_response_never_saved(self):
        (self.cwd / "response").write_text("bad JSON")
        self.assertEqual(self.cli("./collect.sh").returncode, 3)
        self.assertFalse(list(self.cwd.glob("inventory-*")))

    def test_check_baseline_and_retention(self):
        command = ["python3", "audit.py", "check", "--host", "demo", "--json"]
        self.assertEqual(codes(json.loads(self.cli(*command).stdout)["changes"]), {"first_run"})
        self.assertEqual(json.loads(self.cli(*command).stdout)["changes"], [])
        config = self.cwd / "settings.json"
        config.write_text('{"hosts":{"demo":{"retention":2}}}')
        history = self.cwd / "private/history/demo"
        extra = history / "inventory-manual.json"
        extra.touch()
        first = sorted(history.glob("inventory-2*"))[0]
        result = self.cli(*command, "--prune", "--config", config, "--baseline", first)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(first.exists())
        self.assertEqual(self.cli(*command, "--prune", "--config", config).returncode, 0)
        self.assertEqual(len(list(history.glob("inventory-2*"))), 2)
        self.assertTrue(extra.exists())

    def test_notification_privacy(self):
        with patch.dict(os.environ, NTFY_URL="https://example.invalid/topic", NTFY_TOKEN="SECRET"), \
                patch("audit.http.client.HTTPSConnection") as connect:
            connect.return_value.getresponse.return_value.status = 302
            with self.assertRaisesRegex(ValueError, "^notification failed; check private ntfy settings$"):
                audit.notify(audit.Counter(warning=1))
            body = connect.return_value.request.call_args.kwargs["body"]
            self.assertEqual(body, "Homelab audit: 0 critical, 1 warning.")
            connect.return_value.request.assert_called_once()
