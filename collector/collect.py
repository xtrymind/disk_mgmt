#!/usr/bin/env python3
"""Collect a read-only inventory and SMART health snapshot on the Linux host."""
import argparse
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path


def command_json(args, timeout=30):
    result = subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=False)
    try:
        return json.loads(result.stdout), result.returncode
    except (ValueError, TypeError):
        raise RuntimeError(f"{args[0]}: {result.stderr.strip() or 'invalid JSON'}") from None


def smart_summary(data, code):
    messages = [m.get("string", "") for m in data.get("smartctl", {}).get("messages", [])]
    text = " ".join(messages).lower()
    sleeping = "standby" in text or "sleep mode" in text
    status = data.get("smart_status", {}).get("passed")
    temp = data.get("temperature", {}).get("current")
    if temp is None:
        temp = data.get("nvme_smart_health_information_log", {}).get("temperature")
    hours = data.get("power_on_time", {}).get("hours")
    reasons = []
    for bit, description in {
        3: "SMART health status reports failure.",
        4: "A prefail attribute is currently at or below its failure threshold.",
        5: "An attribute previously reached its failure threshold.",
        6: "The device error log contains error records.",
        7: "The self-test log contains failure records.",
    }.items():
        if code & (1 << bit):
            reasons.append(description)
    for attr in data.get("ata_smart_attributes", {}).get("table", []):
        failed = attr.get("when_failed")
        if failed in ("now", "past"):
            reasons.append(f"Attribute {attr.get('name', attr.get('id'))}: "
                           f"{'failing now' if failed == 'now' else 'failed previously'} "
                           f"(value {attr.get('value')}, threshold {attr.get('thresh')}).")
    nvme_warning = data.get("nvme_smart_health_information_log", {}).get("critical_warning")
    if nvme_warning:
        reasons.append(f"NVMe reports critical_warning={nvme_warning}.")
    return {
        "state": "standby" if sleeping else "available" if status is not None else "unavailable",
        "passed": status,
        "temperature_c": temp,
        "power_on_hours": hours,
        "warning": bool(code & 0xF8),
        "exit_status": code,
        "reasons": reasons,
        "messages": messages,
    }


def partitions(node):
    result = []
    mounts = node.get("mountpoints") or []
    for mount in mounts:
        if not mount:
            continue
        entry = {"path": node.get("path"), "mount": mount, "fstype": node.get("fstype")}
        try:
            stat = os.statvfs(mount)
            entry.update(total_bytes=stat.f_blocks * stat.f_frsize,
                         used_bytes=(stat.f_blocks - stat.f_bfree) * stat.f_frsize,
                         available_bytes=stat.f_bavail * stat.f_frsize)
        except OSError:
            pass
        result.append(entry)
    for child in node.get("children", []):
        result.extend(partitions(child))
    return result


def collect():
    data, code = command_json(["lsblk", "--json", "--bytes", "--output",
                               "NAME,KNAME,PATH,TYPE,SIZE,MODEL,SERIAL,TRAN,ROTA,MOUNTPOINTS,FSTYPE"])
    if code:
        raise RuntimeError(f"lsblk exited with {code}")
    disks = []
    for node in data.get("blockdevices", []):
        if node.get("type") != "disk":
            continue
        path = node.get("path")
        if not path:
            continue
        try:
            smart, rc = command_json(["smartctl", "--json", "--all", "--nocheck=standby", path], 45)
            health = smart_summary(smart, rc)
        except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
            health = {"state": "unavailable", "passed": None, "messages": [str(exc)]}
        disks.append({"path": path, "name": node.get("name"), "model": (node.get("model") or "").strip(),
                      "serial": (node.get("serial") or "").strip(), "transport": node.get("tran"),
                      "size_bytes": int(node.get("size") or 0), "rotational": node.get("rota"),
                      "mounts": partitions(node), "smart": health})
    return {"timestamp": int(time.time()), "disks": disks}


def write_snapshot(path, snapshot):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix=".snapshot-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(snapshot, stream, ensure_ascii=False)
        os.chmod(temp, 0o644)
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parents[1] / "data/collector/snapshot.json")
    args = parser.parse_args()
    write_snapshot(args.output, collect())
