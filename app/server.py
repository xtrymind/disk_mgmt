"""DiskWatch dashboard and local snapshot history."""
import json
from contextlib import closing
import os
import sqlite3
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

SNAPSHOT = Path(os.getenv("SNAPSHOT_PATH", "/collector/snapshot.json"))
DATABASE = Path(os.getenv("DATABASE_PATH", "/data/history.sqlite3"))
STALE_SECONDS = int(os.getenv("STALE_SECONDS", "180"))
TEMP_LIMIT = float(os.getenv("TEMP_LIMIT", "55"))
USAGE_LIMIT = float(os.getenv("USAGE_LIMIT", "90"))
RETENTION_DAYS = int(os.getenv("RETENTION_DAYS", "30"))
STATIC = Path(__file__).parent / "static"


def connect():
    DATABASE.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DATABASE, timeout=10)
    db.execute("CREATE TABLE IF NOT EXISTS snapshots (timestamp INTEGER PRIMARY KEY, payload TEXT NOT NULL)")
    return db


def ingest():
    try:
        data = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
        stamp = int(data["timestamp"])
        if not isinstance(data["disks"], list) or stamp <= 0:
            raise ValueError("invalid snapshot")
        with closing(connect()) as db, db:
            db.execute("INSERT OR REPLACE INTO snapshots VALUES (?, ?)", (stamp, json.dumps(data)))
            db.execute("DELETE FROM snapshots WHERE timestamp < ?", (int(time.time()) - RETENTION_DAYS * 86400,))
        return data
    except (OSError, ValueError, KeyError, TypeError, sqlite3.Error):
        return None


def alerts(data, now=None):
    now = time.time() if now is None else now
    if not data:
        return [{"level": "warning", "message": "Snapshot host belum tersedia."}]
    result = []
    if now - data["timestamp"] > STALE_SECONDS:
        result.append({"level": "warning", "message": "Data host sudah kedaluwarsa."})
    for disk in data["disks"]:
        name = disk.get("path", "Disk")
        smart = disk.get("smart") or {}
        reasons = " ".join(smart.get("reasons") or [])
        if smart.get("passed") is False:
            result.append({"level": "critical", "message": f"{name}: SMART gagal. {reasons}".strip()})
        elif smart.get("warning"):
            detail = reasons or "Rincian belum tersedia. Perbarui pengumpul host atau periksa keluaran smartctl."
            result.append({"level": "warning", "message": f"{name}: {detail}"})
        temp = smart.get("temperature_c")
        if isinstance(temp, (int, float)) and temp >= TEMP_LIMIT:
            result.append({"level": "warning", "message": f"{name}: suhu {temp} °C."})
        for mount in disk.get("mounts", []):
            total = mount.get("total_bytes", 0)
            if total and mount.get("used_bytes", 0) / total * 100 >= USAGE_LIMIT:
                result.append({"level": "warning", "message": f"{mount['mount']}: penggunaan ruang tinggi."})
    return result


def history():
    with closing(connect()) as db:
        rows = db.execute("SELECT payload FROM snapshots ORDER BY timestamp DESC LIMIT 1440").fetchall()
    return [json.loads(row[0]) for row in reversed(rows)]


def poll():
    while True:
        ingest()
        time.sleep(15)


class Handler(BaseHTTPRequestHandler):
    def send_body(self, status, body, content_type):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/api/status":
            data = ingest()
            payload = {"snapshot": data, "alerts": alerts(data)}
        elif path == "/api/history":
            payload = history()
        elif path in ("/", "/app.js", "/style.css"):
            filename, mime = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
                              "/style.css": ("style.css", "text/css")}[path]
            self.send_body(200, (STATIC / filename).read_bytes(), mime + "; charset=utf-8")
            return
        elif path == "/health":
            payload = {"ok": True}
        else:
            self.send_body(404, b"Not found", "text/plain")
            return
        self.send_body(200, json.dumps(payload, ensure_ascii=False).encode(), "application/json; charset=utf-8")


if __name__ == "__main__":
    threading.Thread(target=poll, daemon=True).start()
    ThreadingHTTPServer(("0.0.0.0", 8092), Handler).serve_forever()
