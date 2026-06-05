# Home Network Dashboard — User Manual

---

## Overview

The Home Network Dashboard automatically discovers every active device on your home network and keeps a running history of when each device was last seen. It runs entirely on your local network — no cloud account, no external service.

---

## The Dashboard

Open your browser to `http://localhost:5000` (or the host machine's IP on your LAN).

```
┌────────────────────────────────────────────────────────────────────┐
│ 🏠 Home Network Dashboard   Range: 192.168.1.0/24  Interval: 60s  │
├────────────────────────────────────────────────────────────────────┤
│ [Search…]  [All devices ▾]  [⚡ Scan Now]          Auto-refresh: 30s│
├──────────────┬──────────────┬────────────────────────────────────── │
│ 24 Total     │ 18 Online    │ 6 Offline    │ Last Scan: 2026-06-04  │
├────────┬─────────────────┬──────────────┬───────────────────────── │
│ Status │ Hostname        │ IP Address   │ MAC Address  │ …         │
├────────┼─────────────────┼──────────────┼──────────────┼─────────── │
│ ● Online│ proxmox.local  │ 192.168.1.10 │ AA:BB:CC:…  │ …         │
│ ○ Offline│ iphone-carl   │ 192.168.1.22 │ DD:EE:FF:…  │ …         │
└────────────────────────────────────────────────────────────────────┘
```

---

## Header Bar

| Badge | Meaning |
|---|---|
| **Range** | The subnet currently being scanned |
| **Interval** | Seconds between automatic scans |
| **Scans** | Total number of completed scans since startup |

---

## Stat Cards

| Card | Description |
|---|---|
| **Total Devices** | Every device ever seen (online + offline combined) |
| **Online** | Devices that responded in the most recent scan |
| **Offline** | Devices in the database that did not respond in the last scan |
| **Last Scan (UTC)** | Timestamp of the most recently completed scan |

---

## Device Table Columns

| Column | Description |
|---|---|
| **Status** | Green dot = responded in the last scan; Red dot = not seen |
| **Hostname** | DNS / mDNS name reported by nmap, if resolvable |
| **IP Address** | IPv4 address at the time of last detection |
| **MAC Address** | Hardware address (requires root/sudo; shows "N/A" otherwise) |
| **Vendor** | NIC manufacturer derived from MAC OUI (e.g. "Apple", "Samsung") |
| **Last Seen (UTC)** | When the device last responded to a scan |
| **First Seen (UTC)** | When the device was first discovered |

> **Note on MAC addresses:** MAC address and vendor detection require the application to run with root/sudo privileges, because nmap needs raw socket access to send ARP probes. If MAC shows "N/A", restart the app with `sudo`.

---

## Toolbar Controls

### Search Box
Type any part of a hostname, IP address, or MAC address to filter the table in real time. The search is case-insensitive and matches partial strings.

Examples:
- `192.168.1` — show only devices in that IP range
- `ring` — find Ring cameras by hostname
- `samsung` — find Samsung devices by vendor

### Status Filter
Drop-down to limit the view to **All devices**, **Online only**, or **Offline only**.

### ⚡ Scan Now
Triggers an immediate scan without waiting for the next scheduled interval. The button shows a spinner while the scan runs. Results appear automatically after a few seconds.

### Auto-refresh Counter
The table and stat cards automatically refresh every **30 seconds** from the server. The countdown resets whenever you trigger a manual scan.

---

## Sorting the Table
Click any column header to sort by that column. Click again to reverse the sort order. A **↕** icon marks sortable columns.

Useful sort combinations:
- **Last Seen ↓** — see the most recently active devices first
- **Status ↓** — group online devices at the top
- **Vendor ↑** — group by device manufacturer

---

## Understanding Device Status

### Online vs. Offline
A device is marked **Online** if it responded (ping / ARP reply) during the most recent scan. It is marked **Offline** if it did not respond — this is normal for:
- Phones and tablets in sleep mode or away from home
- Smart TVs when powered off
- Devices behind aggressive firewalls

An **Offline** device is **not deleted** from the database. Its history is preserved.

### Hostnames
- Devices with proper mDNS/DNS entries (e.g. Proxmox, Ubuntu Server, some smart TVs) will show a human-readable name.
- Most consumer IoT devices (Ring cameras, phones, tablets) do not broadcast a hostname. The column will show "unknown".
- You can identify these by MAC vendor (e.g. "Ring LLC", "Apple") combined with the IP address.

---

## Configuration Reference (`config.ini`)

```ini
[scanner]
network_range    = 192.168.1.0/24
interval_seconds = 60

[web]
host  = 0.0.0.0
port  = 5000
debug = false
```

| Key | Default | Description |
|---|---|---|
| `network_range` | `192.168.1.0/24` | CIDR subnet to scan. Change to match your router. |
| `interval_seconds` | `60` | Seconds between automatic scans. Minimum recommended: 30. |
| `host` | `0.0.0.0` | Web server listen address. `0.0.0.0` = all interfaces (LAN-accessible). |
| `port` | `5000` | TCP port for the dashboard. Change if 5000 is in use. |
| `debug` | `false` | Flask debug mode. Leave `false` in production. |

After editing `config.ini`, restart the application for changes to take effect.

---

## Database

All discovered hosts are stored in `network.db` (SQLite, in the project folder). This file is created automatically on first run.

### Backup
```bash
cp network.db network.db.bak
```

### Reset (clear all history)
```bash
rm network.db
```
The file will be recreated on the next startup.

### Query directly (optional)
```bash
sqlite3 network.db "SELECT hostname, ip, mac, last_seen FROM hosts ORDER BY last_seen DESC;"
```

---

## Command-Line Options

```
sudo python app.py [--config PATH]
```

| Option | Default | Description |
|---|---|---|
| `--config PATH` | `config.ini` | Path to an alternate config file |

---

## Troubleshooting

### No devices appear / only a few devices appear
- Ensure the app is running with `sudo` (or as root on Linux).
- Confirm `network_range` in `config.ini` matches your actual subnet.
- Some devices (especially phones) sleep aggressively and may not respond to every scan.

### MAC address shows "N/A"
- The app is not running as root. Restart with `sudo python app.py`.

### Dashboard shows "pending…" for Last Scan
- The first scan is still running. nmap can take 20–60 seconds for a /24 subnet on the first pass.

### Port 5000 already in use
- Change `port` in `config.ini` to another value (e.g. `8080`), then restart.

### App crashes on start with "nmap not found"
- Install nmap: `sudo apt install nmap` (Linux) or `brew install nmap` (macOS).

---

## Privacy Note

This tool only scans your own local network and stores data locally on your machine. No data is sent to any external server.
