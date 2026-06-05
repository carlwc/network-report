"""
scanner.py — Home Network Scanner
Continuously scans the local network using nmap, stores results in SQLite.
"""

import nmap
import sqlite3
import threading
import time
import logging
import configparser
import os
from datetime import datetime

LOG = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Database helpers
# ---------------------------------------------------------------------------

DB_PATH = os.path.join(os.path.dirname(__file__), "network.db")


def get_db():
    # timeout=15: wait up to 15 s for a lock to clear instead of raising immediately
    conn = sqlite3.connect(DB_PATH, timeout=15, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_db() as conn:
        # WAL mode allows concurrent reads and writes without blocking each other
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA synchronous=NORMAL")
        conn.execute("""
            CREATE TABLE IF NOT EXISTS hosts (
                mac         TEXT PRIMARY KEY,
                ip          TEXT NOT NULL,
                hostname    TEXT,
                vendor      TEXT,
                first_seen  TEXT NOT NULL,
                last_seen   TEXT NOT NULL,
                is_online   INTEGER NOT NULL DEFAULT 0
            )
        """)
        conn.commit()
    LOG.info("Database initialised at %s", DB_PATH)


def upsert_host(mac: str, ip: str, hostname: str, vendor: str, now: str):
    with get_db() as conn:
        existing = conn.execute(
            "SELECT first_seen FROM hosts WHERE mac = ?", (mac,)
        ).fetchone()
        if existing:
            conn.execute(
                """UPDATE hosts
                   SET ip=?, hostname=?, vendor=?, last_seen=?, is_online=1
                   WHERE mac=?""",
                (ip, hostname, vendor, now, mac),
            )
        else:
            conn.execute(
                """INSERT INTO hosts (mac, ip, hostname, vendor, first_seen, last_seen, is_online)
                   VALUES (?, ?, ?, ?, ?, ?, 1)""",
                (mac, ip, hostname, vendor, now, now),
            )
        conn.commit()


def mark_all_offline():
    """Called at the start of each scan cycle; hosts found online get updated back."""
    with get_db() as conn:
        conn.execute("UPDATE hosts SET is_online = 0")
        conn.commit()


def get_all_hosts():
    with get_db() as conn:
        rows = conn.execute(
            "SELECT * FROM hosts ORDER BY is_online DESC, last_seen DESC"
        ).fetchall()
        return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Scanner
# ---------------------------------------------------------------------------

class NetworkScanner:
    """
    Wraps python-nmap and runs periodic scans in a background thread.
    """

    def __init__(self, network_range: str, interval: int):
        self.network_range = network_range
        self.interval = interval          # seconds between scans
        self._nm = nmap.PortScanner()
        self._thread: threading.Thread | None = None
        self._stop_event = threading.Event()
        self.last_scan: str | None = None
        self.scan_count = 0

    # ------------------------------------------------------------------
    def scan_once(self):
        """Run a single -sn (ping/ARP) scan and persist results."""
        now = datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
        LOG.info("Starting scan of %s …", self.network_range)

        try:
            # -sn: no port scan  |  --send-ip falls back gracefully when not root
            # Run as root/sudo for reliable MAC + vendor info.
            self._nm.scan(
                hosts=self.network_range,
                arguments="-sn --host-timeout 10s",
            )
        except nmap.PortScannerError as exc:
            LOG.error("nmap error: %s", exc)
            return

        mark_all_offline()

        found = 0
        for host_ip in self._nm.all_hosts():
            host_data = self._nm[host_ip]

            # Hostname
            hostnames = host_data.get("hostnames", [])
            hostname = hostnames[0].get("name", "") if hostnames else ""
            hostname = hostname or host_ip  # fall back to IP string

            # MAC / vendor  (only available when running as root)
            addresses = host_data.get("addresses", {})
            mac = addresses.get("mac", "N/A")
            vendor_dict = host_data.get("vendor", {})
            vendor = vendor_dict.get(mac, "") if mac != "N/A" else ""

            upsert_host(mac, host_ip, hostname, vendor, now)
            found += 1

        self.last_scan = now
        self.scan_count += 1
        LOG.info("Scan #%d complete — %d host(s) online", self.scan_count, found)

    # ------------------------------------------------------------------
    def _loop(self):
        while not self._stop_event.is_set():
            try:
                self.scan_once()
            except Exception:
                LOG.exception("Unhandled error in scanner loop")
            self._stop_event.wait(timeout=self.interval)

    def start(self):
        init_db()
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True, name="scanner")
        self._thread.start()
        LOG.info("Scanner started (interval=%ds, range=%s)", self.interval, self.network_range)

    def stop(self):
        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=15)
        LOG.info("Scanner stopped")


# ---------------------------------------------------------------------------
# Config loader
# ---------------------------------------------------------------------------

def load_config(path: str = None) -> configparser.ConfigParser:
    cfg = configparser.ConfigParser()
    cfg["scanner"] = {
        "network_range": "192.168.1.0/24",
        "interval_seconds": "60",
    }
    cfg["web"] = {
        "host": "0.0.0.0",
        "port": "5000",
        "debug": "false",
    }
    if path and os.path.exists(path):
        cfg.read(path)
        LOG.info("Config loaded from %s", path)
    else:
        LOG.info("No config file found; using defaults")
    return cfg


# ---------------------------------------------------------------------------
# Stand-alone entry point (scanner only, no web UI)
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    cfg = load_config("config.ini")
    scanner = NetworkScanner(
        network_range=cfg["scanner"]["network_range"],
        interval=int(cfg["scanner"]["interval_seconds"]),
    )
    scanner.start()
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        scanner.stop()
