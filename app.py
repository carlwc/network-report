"""
app.py — Home Network Dashboard
Starts the background scanner and serves the web UI + REST API.

Usage:
    sudo python app.py              # uses config.ini if present
    sudo python app.py --config /path/to/config.ini
"""

import argparse
import logging
import os
import sys

from flask import Flask, jsonify, render_template_string

from scanner import NetworkScanner, get_all_hosts, load_config

# ---------------------------------------------------------------------------
# Logging
# ---------------------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
LOG = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Flask app
# ---------------------------------------------------------------------------
app = Flask(__name__)

# Will be set in main()
_scanner: NetworkScanner | None = None


@app.route("/")
def index():
    return render_template_string(DASHBOARD_HTML)


@app.route("/api/hosts")
def api_hosts():
    return jsonify(get_all_hosts())


@app.route("/api/status")
def api_status():
    return jsonify(
        {
            "last_scan": _scanner.last_scan if _scanner else None,
            "scan_count": _scanner.scan_count if _scanner else 0,
            "network_range": _scanner.network_range if _scanner else None,
            "interval_seconds": _scanner.interval if _scanner else None,
        }
    )


@app.route("/api/scan", methods=["POST"])
def api_scan():
    """Trigger an immediate scan (runs in background thread)."""
    import threading
    if _scanner:
        t = threading.Thread(target=_scanner.scan_once, daemon=True)
        t.start()
        return jsonify({"status": "scan triggered"})
    return jsonify({"error": "scanner not running"}), 503


# ---------------------------------------------------------------------------
# Dashboard HTML (single-file, no external build step needed)
# ---------------------------------------------------------------------------
DASHBOARD_HTML = r"""<!DOCTYPE html>
<html lang="en" data-theme="dark">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Home Network Dashboard</title>
<style>
  /* ── Theme tokens ─────────────────────────────────────────────────── */
  :root,
  [data-theme="dark"] {
    --bg:        #0d1117;
    --surface:   #161b22;
    --border:    #30363d;
    --text:      #e6edf3;
    --muted:     #8b949e;
    --green:     #3fb950;
    --red:       #f85149;
    --blue:      #58a6ff;
    --radius:    8px;
    --theme-btn: "☀️  Light mode";
  }
  [data-theme="light"] {
    --bg:        #f6f8fa;
    --surface:   #ffffff;
    --border:    #d0d7de;
    --text:      #1f2328;
    --muted:     #656d76;
    --green:     #1a7f37;
    --red:       #d1242f;
    --blue:      #0969da;
    --radius:    8px;
    --theme-btn: "🌙  Dark mode";
  }

  /* ── Reset ────────────────────────────────────────────────────────── */
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { background: var(--bg); color: var(--text); font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif; font-size: 14px; min-height: 100vh; transition: background .2s, color .2s; }

  /* ── Header ───────────────────────────────────────────────────────── */
  header { background: var(--surface); border-bottom: 1px solid var(--border); padding: 16px 24px; display: flex; align-items: center; gap: 16px; flex-wrap: wrap; }
  header h1 { font-size: 18px; font-weight: 600; color: var(--blue); flex: 1; }
  .badge { background: var(--border); border-radius: 12px; padding: 3px 10px; font-size: 12px; color: var(--muted); }
  .badge span { color: var(--text); font-weight: 600; }

  /* ── Toolbar ──────────────────────────────────────────────────────── */
  .toolbar { display: flex; gap: 10px; align-items: center; flex-wrap: wrap; padding: 16px 24px; }
  .toolbar input[type=search] { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); color: var(--text); padding: 7px 12px; font-size: 13px; width: 220px; outline: none; transition: border-color .15s; }
  .toolbar input[type=search]:focus { border-color: var(--blue); }
  .toolbar select { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); color: var(--text); padding: 7px 12px; font-size: 13px; outline: none; cursor: pointer; }
  .btn { background: var(--blue); border: none; border-radius: var(--radius); color: #fff; cursor: pointer; font-size: 13px; font-weight: 600; padding: 7px 14px; transition: opacity .15s; }
  [data-theme="light"] .btn { color: #fff; }
  .btn:hover { opacity: 0.82; }
  .btn.outline { background: transparent; border: 1px solid var(--border); color: var(--text); }
  .btn.outline:hover { border-color: var(--blue); color: var(--blue); }
  /* theme-toggle renders its label via CSS so we never touch the DOM */
  #theme-toggle::after { content: var(--theme-btn); }
  .spacer { flex: 1; }
  #refresh-status { font-size: 12px; color: var(--muted); }

  /* ── Timezone badge ───────────────────────────────────────────────── */
  .tz-badge { font-size: 11px; color: var(--muted); background: var(--border); border-radius: 10px; padding: 2px 8px; white-space: nowrap; }

  /* ── Stat cards ───────────────────────────────────────────────────── */
  .stats { display: flex; gap: 12px; padding: 0 24px 16px; flex-wrap: wrap; }
  .stat-card { background: var(--surface); border: 1px solid var(--border); border-radius: var(--radius); padding: 14px 18px; min-width: 140px; }
  .stat-card .label { font-size: 11px; color: var(--muted); text-transform: uppercase; letter-spacing: .05em; }
  .stat-card .value { font-size: 26px; font-weight: 700; margin-top: 4px; }
  .stat-card.online  .value { color: var(--green); }
  .stat-card.offline .value { color: var(--red); }
  .stat-card.total   .value { color: var(--blue); }
  .stat-card.scan    .value { font-size: 13px; color: var(--text); margin-top: 6px; word-break: break-all; }

  /* ── Table ────────────────────────────────────────────────────────── */
  .table-wrap { padding: 0 24px 40px; overflow-x: auto; }
  table { border-collapse: collapse; width: 100%; min-width: 640px; }
  thead th { background: var(--surface); border-bottom: 1px solid var(--border); color: var(--muted); font-size: 11px; font-weight: 600; letter-spacing: .05em; padding: 10px 14px; text-align: left; text-transform: uppercase; cursor: pointer; user-select: none; white-space: nowrap; }
  thead th:hover { color: var(--text); }
  thead th .sort-icon { margin-left: 4px; opacity: .5; }
  tbody tr { border-bottom: 1px solid var(--border); transition: background .1s; }
  tbody tr:hover { background: var(--surface); }
  tbody td { padding: 10px 14px; vertical-align: middle; }
  .dot { display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 6px; }
  .dot.online  { background: var(--green); box-shadow: 0 0 6px var(--green); }
  .dot.offline { background: var(--red); }
  .mono { font-family: "SFMono-Regular", Consolas, monospace; font-size: 13px; }
  .muted-cell { color: var(--muted); font-style: italic; }
  #empty { text-align: center; padding: 48px; color: var(--muted); display: none; }

  /* ── Spinner ──────────────────────────────────────────────────────── */
  .spinner { display: inline-block; width: 14px; height: 14px; border: 2px solid var(--border); border-top-color: var(--blue); border-radius: 50%; animation: spin .7s linear infinite; vertical-align: middle; margin-left: 6px; }
  @keyframes spin { to { transform: rotate(360deg); } }
</style>
</head>
<body>

<header>
  <h1>🏠 Home Network Dashboard</h1>
  <div class="badge">Range: <span id="hdr-range">—</span></div>
  <div class="badge">Interval: <span id="hdr-interval">—</span>s</div>
  <div class="badge">Scans: <span id="hdr-count">0</span></div>
  <button class="btn outline" id="theme-toggle" onclick="toggleTheme()" title="Toggle dark / light mode"></button>
</header>

<div class="toolbar">
  <input type="search" id="search" placeholder="Search hostname, IP, MAC…" />
  <select id="filter-status">
    <option value="all">All devices</option>
    <option value="online">Online only</option>
    <option value="offline">Offline only</option>
  </select>
  <button class="btn outline" id="scan-btn" onclick="triggerScan()">⚡ Scan Now</button>
  <div class="spacer"></div>
  <span class="tz-badge" id="tz-label"></span>
  <label style="font-size:12px;color:var(--muted);display:flex;align-items:center;gap:6px;">
    Refresh
    <select id="refresh-select" style="background:var(--surface);border:1px solid var(--border);border-radius:var(--radius);color:var(--text);padding:4px 8px;font-size:12px;outline:none;cursor:pointer;">
      <option value="30">30 s</option>
      <option value="60" selected>1 min</option>
      <option value="120">2 min</option>
      <option value="300">5 min</option>
      <option value="600">10 min</option>
      <option value="0">Off</option>
    </select>
  </label>
  <span id="refresh-status"></span>
</div>

<div class="stats">
  <div class="stat-card total">
    <div class="label">Total Devices</div>
    <div class="value" id="stat-total">—</div>
  </div>
  <div class="stat-card online">
    <div class="label">Online</div>
    <div class="value" id="stat-online">—</div>
  </div>
  <div class="stat-card offline">
    <div class="label">Offline</div>
    <div class="value" id="stat-offline">—</div>
  </div>
  <div class="stat-card scan">
    <div class="label">Last Scan</div>
    <div class="value" id="stat-last-scan">—</div>
  </div>
</div>

<div class="table-wrap">
  <table>
    <thead>
      <tr>
        <th data-col="is_online">Status <span class="sort-icon">↕</span></th>
        <th data-col="hostname">Hostname <span class="sort-icon">↕</span></th>
        <th data-col="ip">IP Address <span class="sort-icon">↕</span></th>
        <th data-col="mac">MAC Address <span class="sort-icon">↕</span></th>
        <th data-col="vendor">Vendor <span class="sort-icon">↕</span></th>
        <th data-col="last_seen">Last Seen <span class="sort-icon">↕</span></th>
        <th data-col="first_seen">First Seen <span class="sort-icon">↕</span></th>
      </tr>
    </thead>
    <tbody id="host-tbody"></tbody>
  </table>
  <div id="empty">No devices found yet — waiting for the first scan…</div>
</div>

<script>
// ============================================================
// Theme
// ============================================================
const html = document.documentElement;

function applyTheme(theme) {
  html.setAttribute('data-theme', theme);
  localStorage.setItem('nd-theme', theme);
}

function toggleTheme() {
  applyTheme(html.getAttribute('data-theme') === 'dark' ? 'light' : 'dark');
}

// Restore saved preference (or honour OS preference)
(function () {
  const saved = localStorage.getItem('nd-theme');
  if (saved) { applyTheme(saved); return; }
  if (window.matchMedia && window.matchMedia('(prefers-color-scheme: light)').matches) {
    applyTheme('light');
  }
})();

// ============================================================
// Timezone helpers
// ============================================================
const localTz = Intl.DateTimeFormat().resolvedOptions().timeZone;
document.getElementById('tz-label').textContent = localTz;

/**
 * Convert a UTC datetime string from the server ("YYYY-MM-DD HH:MM:SS")
 * into a human-readable local-time string.
 */
function toLocal(utcStr) {
  if (!utcStr) return '—';
  // Appending 'Z' tells Date() this is UTC, not local
  const d = new Date(utcStr.replace(' ', 'T') + 'Z');
  if (isNaN(d)) return utcStr;
  return d.toLocaleString(undefined, {
    year:   'numeric',
    month:  '2-digit',
    day:    '2-digit',
    hour:   '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  });
}

// ============================================================
// Data
// ============================================================
let allHosts = [];
let sortCol  = 'is_online';
let sortAsc  = false;

async function fetchHosts() {
  const r = await fetch('/api/hosts');
  allHosts = await r.json();
  render();
}

async function fetchStatus() {
  const r = await fetch('/api/status');
  const s = await r.json();
  document.getElementById('hdr-range').textContent    = s.network_range    || '—';
  document.getElementById('hdr-interval').textContent = s.interval_seconds ?? '—';
  document.getElementById('hdr-count').textContent    = s.scan_count        ?? 0;
  document.getElementById('stat-last-scan').textContent = s.last_scan ? toLocal(s.last_scan) : 'pending…';
}

async function triggerScan() {
  const btn = document.getElementById('scan-btn');
  btn.disabled = true;
  btn.innerHTML = 'Scanning… <span class="spinner"></span>';
  await fetch('/api/scan', { method: 'POST' });
  setTimeout(async () => {
    await Promise.all([fetchHosts(), fetchStatus()]);
    btn.disabled = false;
    btn.textContent = '⚡ Scan Now';
  }, 4000);
}

// ============================================================
// Render
// ============================================================
function render() {
  const query  = document.getElementById('search').value.toLowerCase();
  const filter = document.getElementById('filter-status').value;

  let rows = allHosts.filter(h => {
    if (filter === 'online'  && !h.is_online) return false;
    if (filter === 'offline' &&  h.is_online) return false;
    if (query) {
      const hay = `${h.hostname} ${h.ip} ${h.mac} ${h.vendor}`.toLowerCase();
      if (!hay.includes(query)) return false;
    }
    return true;
  });

  rows.sort((a, b) => {
    let va = a[sortCol] ?? '', vb = b[sortCol] ?? '';
    if (typeof va === 'number') return sortAsc ? va - vb : vb - va;
    va = String(va).toLowerCase(); vb = String(vb).toLowerCase();
    return sortAsc ? va.localeCompare(vb) : vb.localeCompare(va);
  });

  const tbody = document.getElementById('host-tbody');
  const empty = document.getElementById('empty');

  if (rows.length === 0) {
    tbody.innerHTML = '';
    empty.style.display = 'block';
  } else {
    empty.style.display = 'none';
    tbody.innerHTML = rows.map(h => `
      <tr>
        <td><span class="dot ${h.is_online ? 'online' : 'offline'}"></span>${h.is_online ? 'Online' : 'Offline'}</td>
        <td>${h.hostname && h.hostname !== h.ip ? h.hostname : '<span class="muted-cell">unknown</span>'}</td>
        <td class="mono">${h.ip}</td>
        <td class="mono">${h.mac}</td>
        <td>${h.vendor || '<span class="muted-cell">—</span>'}</td>
        <td class="mono">${toLocal(h.last_seen)}</td>
        <td class="mono">${toLocal(h.first_seen)}</td>
      </tr>`).join('');
  }

  document.getElementById('stat-total').textContent   = allHosts.length;
  document.getElementById('stat-online').textContent  = allHosts.filter(h =>  h.is_online).length;
  document.getElementById('stat-offline').textContent = allHosts.filter(h => !h.is_online).length;
}

// ============================================================
// Sorting
// ============================================================
document.querySelectorAll('thead th[data-col]').forEach(th => {
  th.addEventListener('click', () => {
    const col = th.dataset.col;
    if (sortCol === col) sortAsc = !sortAsc; else { sortCol = col; sortAsc = true; }
    render();
  });
});

// ============================================================
// Live search / filter
// ============================================================
document.getElementById('search').addEventListener('input', render);
document.getElementById('filter-status').addEventListener('change', render);

// ============================================================
// Auto-refresh (configurable, default 60 s)
// ============================================================
const refreshLabel  = document.getElementById('refresh-status');
const refreshSelect = document.getElementById('refresh-select');

// Restore saved interval
const savedInterval = localStorage.getItem('nd-refresh');
if (savedInterval !== null) {
  refreshSelect.value = savedInterval;
}

let refreshInterval = parseInt(refreshSelect.value, 10);
let countdown = refreshInterval;

function updateRefreshLabel() {
  if (refreshInterval === 0) {
    refreshLabel.textContent = '';
    return;
  }
  refreshLabel.textContent = countdown > 0 ? `${countdown}s` : '…';
}

refreshSelect.addEventListener('change', () => {
  refreshInterval = parseInt(refreshSelect.value, 10);
  countdown = refreshInterval;
  localStorage.setItem('nd-refresh', refreshSelect.value);
  updateRefreshLabel();
});

setInterval(() => {
  if (refreshInterval === 0) return;
  countdown--;
  updateRefreshLabel();
  if (countdown <= 0) {
    countdown = refreshInterval;
    Promise.all([fetchHosts(), fetchStatus()]);
  }
}, 1000);

updateRefreshLabel();

// ============================================================
// Init
// ============================================================
Promise.all([fetchHosts(), fetchStatus()]);
</script>
</body>
</html>
"""


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main():
    global _scanner

    parser = argparse.ArgumentParser(description="Home Network Dashboard")
    # Default config path is always relative to this script's directory,
    # so the app finds config.ini regardless of the working directory it's
    # launched from (e.g. via cron or systemd).
    default_cfg = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.ini")
    parser.add_argument("--config", default=default_cfg, help="Path to config file")
    args = parser.parse_args()

    cfg = load_config(args.config)

    _scanner = NetworkScanner(
        network_range=cfg["scanner"]["network_range"],
        interval=int(cfg["scanner"]["interval_seconds"]),
    )
    _scanner.start()

    host = cfg["web"]["host"]
    port = int(cfg["web"]["port"])
    debug = cfg["web"].getboolean("debug", fallback=False)

    LOG.info("Dashboard available at http://%s:%d", host if host != "0.0.0.0" else "localhost", port)

    try:
        app.run(host=host, port=port, debug=debug, use_reloader=False)
    finally:
        _scanner.stop()


if __name__ == "__main__":
    main()
