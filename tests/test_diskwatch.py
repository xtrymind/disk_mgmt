import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


collector = load("collector", ROOT / "collector" / "collect.py")
server = load("server", ROOT / "app" / "server.py")


class DiskWatchTests(unittest.TestCase):
    def test_smart(self):
        result = collector.smart_summary({"smart_status": {"passed": False},
                                          "temperature": {"current": 57}}, 8)
        self.assertFalse(result["passed"])
        self.assertTrue(result["warning"])
        self.assertEqual(result["temperature_c"], 57)

    def test_standby(self):
        result = collector.smart_summary({"smartctl": {"messages": [{"string": "Device is in STANDBY mode"}]}}, 2)
        self.assertEqual(result["state"], "standby")
        self.assertFalse(result["warning"])

    def test_warning_details(self):
        data = {"smart_status": {"passed": True}, "ata_smart_attributes": {"table": [
            {"name": "Example", "when_failed": "past", "value": 90, "thresh": 10}]}}
        smart = collector.smart_summary(data, 32 | 64)
        self.assertEqual(smart["exit_status"], 96)
        self.assertEqual(len(smart["reasons"]), 3)
        alert = server.alerts({"timestamp": 100, "disks": [{"path": "/dev/sdb", "smart": smart}]}, now=100)
        self.assertIn("device error log", alert[0]["message"])
        self.assertIn("Example", alert[0]["message"])

    def test_alerts(self):
        data = {"timestamp": 100, "disks": [{"path": "/dev/sdb", "smart": {"passed": False, "temperature_c": 60},
                "mounts": [{"mount": "/mnt/test", "total_bytes": 100, "used_bytes": 95}]}]}
        self.assertEqual(len(server.alerts(data, now=1000)), 4)
        self.assertEqual(server.alerts(None)[0]["level"], "warning")

    def test_snapshot_and_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            server.SNAPSHOT = Path(tmp) / "snapshot.json"
            server.DATABASE = Path(tmp) / "history.sqlite3"
            snapshot = {"timestamp": 2000000000, "disks": []}
            collector.write_snapshot(server.SNAPSHOT, snapshot)
            self.assertEqual(server.ingest(), snapshot)
            self.assertEqual(server.history(), [snapshot])
            server.ingest()
            self.assertEqual(len(server.history()), 1)


if __name__ == "__main__":
    unittest.main()
