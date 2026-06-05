# Home Network Dashboard

A lightweight Python application that continuously scans your home network and displays every discovered device — hostname, IP address, MAC address, vendor, and last-seen time — in a browser-based dashboard.

---

## Requirements

| Requirement | Notes |
|---|---|
| Python 3.10 or newer | `python3 --version` |
| `nmap` system package | Must be installed separately (see below) |
| `sudo` / root access | Required for MAC address and vendor detection |

---

## 1 — Install `nmap`

### Ubuntu / Debian
```bash
sudo apt update && sudo apt install nmap -y
```

### macOS (Homebrew)
```bash
brew install nmap
```

### Windows
Download the installer from https://nmap.org/download.html and add the install directory to your `PATH`.

---

## 2 — Clone / download the project

If you received the project as a folder, place it somewhere convenient, e.g. `~/network-report`.

```bash
cd ~/network-report
```

---

## 3 — Create a Python virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate        # macOS / Linux
# .venv\Scripts\activate         # Windows PowerShell
```

---

## 4 — Install Python dependencies

```bash
pip install -r requirements.txt
```

---

## 5 — Edit `config.ini`

Open `config.ini` in any text editor and set `network_range` to your home subnet.

**How to find your subnet:**

```bash
# Linux / macOS
ip route          # look for a line like: 192.168.1.0/24 dev eth0
# or
ifconfig | grep "inet "

# Windows
ipconfig          # look for "IPv4 Address" and "Subnet Mask"
```

A typical home subnet is `192.168.1.0/24` or `10.0.0.0/24`.

```ini
[scanner]
network_range    = 192.168.1.0/24   ; <-- change this
interval_seconds = 60               ; scan every 60 seconds

[web]
host = 0.0.0.0
port = 5000
debug = false
```

---

## 6 — Run the application

MAC address and vendor detection require root / administrator privileges.

### Linux / macOS
```bash
sudo .venv/bin/python app.py
```

Or activate the venv first, then:
```bash
source .venv/bin/activate
sudo $(which python) app.py
```

### Windows (run as Administrator)
```powershell
.venv\Scripts\python app.py
```

### Custom config file path
```bash
sudo .venv/bin/python app.py --config /path/to/my-config.ini
```

---

## 7 — Open the dashboard

Navigate to:

```
http://localhost:5000
```

If you want to access it from another device on the same network, use the host machine's IP address:

```
http://192.168.1.x:5000
```

---

## Running as a systemd service (Linux, auto-start on boot)

Create `/etc/systemd/system/network-dashboard.service`:

```ini
[Unit]
Description=Home Network Dashboard
After=network.target

[Service]
Type=simple
User=root
WorkingDirectory=/home/youruser/network-report
ExecStart=/home/youruser/network-report/.venv/bin/python app.py
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

Then enable and start:
```bash
sudo systemctl daemon-reload
sudo systemctl enable --now network-dashboard
sudo journalctl -u network-dashboard -f   # view live logs
```

---

## Files

| File | Purpose |
|---|---|
| `app.py` | Flask web application + entry point |
| `scanner.py` | Network scanning logic + database layer |
| `config.ini` | User-editable configuration |
| `requirements.txt` | Python package dependencies |
| `network.db` | SQLite database (auto-created on first run) |
| `README.md` | This file |
| `USER_MANUAL.md` | Dashboard usage guide |
