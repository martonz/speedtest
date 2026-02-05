from flask import Flask, render_template_string, request, Response, jsonify
import subprocess
from datetime import datetime
import time
import re
import random

app = Flask(__name__)
IFACE = "wlan0"

# Cache configuration
scan_cache = {"data": [], "timestamp": 0}
CACHE_DURATION = 10  # seconds


def get_temp():
    try:
        out = subprocess.check_output(["vcgencmd", "measure_temp"]).decode()
        return out.replace("temp=", "").strip()
    except:
        return "N/A"


def get_memory():
    try:
        out = subprocess.check_output(["free", "-m"]).decode()
        lines = out.splitlines()
        mem_line = lines[1].split()
        total = int(mem_line[1])
        used = int(mem_line[2])
        free = int(mem_line[3])
        available = int(mem_line[6])

        return {
            "total": total,
            "used": used,
            "free": free,
            "available": available,
            "percent": round((used / total) * 100, 1)
        }
    except:
        return {
            "total": 0,
            "used": 0,
            "free": 0,
            "available": 0,
            "percent": 0
        }


def scan_wifi():
    global scan_cache
    now = time.time()

    # Return cached data if recent
    if now - scan_cache["timestamp"] < CACHE_DURATION:
        return scan_cache["data"]

    try:
        out = subprocess.check_output(
            ["sudo", "iw", "dev", IFACE, "scan"],
            stderr=subprocess.DEVNULL,
            timeout=15
        ).decode(errors="ignore")
    except subprocess.TimeoutExpired:
        return scan_cache.get("data", [{"ssid": "Scan timeout", "bssid": "N/A", "signal": "N/A", "channel": "N/A"}])
    except subprocess.CalledProcessError:
        return scan_cache.get("data", [{"ssid": "Scan failed - check permissions", "bssid": "N/A", "signal": "N/A",
                                        "channel": "N/A"}])
    except Exception as e:
        return scan_cache.get("data", [{"ssid": f"Error: {str(e)}", "bssid": "N/A", "signal": "N/A", "channel": "N/A"}])

    networks = []
    current = None

    for line in out.splitlines():
        line = line.strip()
        if line.startswith("BSS "):
            if current and "ssid" in current:
                networks.append(current)
            current = {"bssid": line.split()[1][:17], "signal": "?", "channel": "?", "freq": ""}
        elif current:
            if "signal:" in line:
                try:
                    sig = line.split("signal:")[1].strip().split()[0]
                    current["signal"] = sig + " dBm"
                except:
                    current["signal"] = "?"
            elif line.startswith("freq:"):
                try:
                    current["freq"] = line.split("freq:")[1].strip()
                except:
                    pass
            elif line.startswith("DS Parameter set:"):
                try:
                    channel_match = re.search(r'channel (\d+)', line)
                    if channel_match:
                        current["channel"] = channel_match.group(1)
                except:
                    pass
            elif line.startswith("* primary channel:"):
                try:
                    current["channel"] = line.split(":")[-1].strip()
                except:
                    pass
            elif line.startswith("SSID:"):
                current["ssid"] = line[5:].strip() or "Hidden"

    if current and "ssid" in current:
        networks.append(current)

    # If channel is still "?" but we have frequency, calculate channel
    for net in networks:
        if net["channel"] == "?" and net["freq"]:
            try:
                freq = int(net["freq"])
                if 2412 <= freq <= 2484:
                    net["channel"] = str((freq - 2407) // 5)
                elif 5170 <= freq <= 5825:
                    net["channel"] = str((freq - 5000) // 5)
            except:
                pass

    # Update cache
    scan_cache = {"data": networks, "timestamp": now}
    return networks


def get_current_network():
    try:
        out = subprocess.check_output(["iwgetid", IFACE, "-r"], timeout=2).decode().strip()
        return out
    except:
        return None


# Speed Test Routes
@app.route("/speedtest")
"""Handle GET requests to the /speedtest endpoint.

This Flask view renders and returns the SPEEDTEST_HTML template using
render_template_string, producing the HTML for the speedtest page.

Returns:
  str: Rendered HTML content for the speedtest page.
"""
def speedtest():
    return render_template_string(SPEEDTEST_HTML)


@app.route("/speedtest/size")
def speedtest_size():
    # Return a random size between 10MB and 100MB
    size_mb = random.randint(10, 100)
    return jsonify({"size_mb": size_mb})


@app.route("/speedtest/download/<int:size_mb>")
def speedtest_download(size_mb):
    # Generate random size of data (between 10-100MB)
    if size_mb < 10 or size_mb > 100:
        size_mb = random.randint(10, 100)

    chunk_size = 1024 * 1024  # 1MB chunks

    def generate():
        data = b'0' * chunk_size
        for _ in range(size_mb):
            yield data

    return Response(generate(), mimetype='application/octet-stream')


@app.route("/speedtest/upload", methods=['POST'])
def speedtest_upload():
    # Receive upload data and discard it
    total = 0
    chunk_size = 8192
    while True:
        chunk = request.stream.read(chunk_size)
        if not chunk:
            break
        total += len(chunk)

    return jsonify({"received": total})


# Main Dashboard Route
@app.route("/")
def index():
    nets = scan_wifi()

    # Sort by signal strength
    def signal_key(x):
        try:
            return float(x.get("signal", "-100").split()[0])
        except:
            return -100

    nets.sort(key=signal_key, reverse=True)

    # Limit to top 30 networks for Pi Zero W
    nets = nets[:30]

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    temp = get_temp()
    current_net = get_current_network()
    memory = get_memory()
    cache_age = int(time.time() - scan_cache["timestamp"])

    return render_template_string(
        HTML,
        networks=nets,
        time=now,
        temp=temp,
        network_count=len(nets),
        current_network=current_net,
        memory=memory,
        cache_age=cache_age
    )


# HTML Templates
HTML = """
<!doctype html>
<html>
<head>
  <title>Raspberry Pi WiFi Dashboard</title>
  <meta http-equiv="refresh" content="15">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <style>
    body { 
      font-family: Arial, sans-serif; 
      background: #0f172a; 
      color: white; 
      padding: 15px;
      margin: 0;
      font-size: 14px;
    }
    h1 { 
      color: #38bdf8; 
      font-size: 20px;
      margin: 0 0 15px 0;
    }
    .top { 
      display: flex; 
      justify-content: space-between; 
      align-items: center;
      margin-bottom: 20px;
      flex-wrap: wrap;
      gap: 15px;
    }
    .card { 
      background: #1e293b; 
      padding: 10px 15px; 
      border-radius: 8px;
      font-size: 12px;
      line-height: 1.6;
    }
    .mem-bar {
      background: #334155;
      width: 100%;
      height: 8px;
      border-radius: 4px;
      margin-top: 5px;
      overflow: hidden;
    }
    .mem-fill {
      height: 100%;
      border-radius: 4px;
      transition: width 0.3s;
    }
    .mem-low { background: #22c55e; }
    .mem-medium { background: #f59e0b; }
    .mem-high { background: #ef4444; }
    .refresh-btn {
      background: #3b82f6;
      color: white;
      border: none;
      padding: 8px 16px;
      border-radius: 6px;
      cursor: pointer;
      font-size: 12px;
      margin-top: 10px;
      margin-right: 10px;
    }
    .refresh-btn:hover {
      background: #2563eb;
    }
    .speedtest-btn {
      background: #8b5cf6;
      color: white;
      border: none;
      padding: 8px 16px;
      border-radius: 6px;
      cursor: pointer;
      font-size: 12px;
      margin-top: 10px;
      text-decoration: none;
      display: inline-block;
    }
    .speedtest-btn:hover {
      background: #7c3aed;
    }
    table { 
      border-collapse: collapse; 
      width: 100%; 
      margin-top: 15px;
      font-size: 12px;
    }
    th, td { 
      border-bottom: 1px solid #1e293b; 
      padding: 8px 6px; 
      text-align: left;
    }
    th { 
      color: #7dd3fc;
      background: #1e293b;
      position: sticky;
      top: 0;
    }
    .connected {
      background: #065f46;
    }
    .signal-bar {
      background: #1e293b;
      width: 60px;
      height: 6px;
      border-radius: 3px;
      display: inline-block;
      margin-left: 8px;
      vertical-align: middle;
    }
    .signal-fill {
      background: #22c55e;
      height: 100%;
      border-radius: 3px;
      transition: width 0.3s;
    }
    .weak { background: #ef4444 !important; }
    .medium { background: #f59e0b !important; }
    .strong { background: #22c55e !important; }
    @media (max-width: 600px) {
      body { font-size: 12px; }
      th, td { padding: 6px 4px; font-size: 11px; }
      .bssid { display: none; }
      .top { flex-direction: column; align-items: stretch; }
    }
  </style>
</head>
<body>
  <div class="top">
    <div style="flex: 1;">
      <h1>📡 Raspberry Pi WiFi Dashboard</h1>
      {% if current_network %}
      <div style="color: #22c55e; font-size: 12px;">✓ Connected to: {{ current_network }}</div>
      {% endif %}
    </div>
    <div class="card" style="min-width: 200px;">
      🕒 {{ time }}<br>
      🌡️ {{ temp }}<br>
      📶 {{ network_count }} networks<br>
      💾 RAM: {{ memory.used }}MB / {{ memory.total }}MB ({{ memory.percent }}%)
      <div class="mem-bar">
        {% if memory.percent < 60 %}
          <div class="mem-fill mem-low" style="width: {{ memory.percent }}%"></div>
        {% elif memory.percent < 80 %}
          <div class="mem-fill mem-medium" style="width: {{ memory.percent }}%"></div>
        {% else %}
          <div class="mem-fill mem-high" style="width: {{ memory.percent }}%"></div>
        {% endif %}
      </div>
    </div>
  </div>

  <button class="refresh-btn" onclick="location.reload()">🔄 Refresh Now</button>
  <a href="/speedtest" class="speedtest-btn">⚡ Speed Test</a>

  <table>
    <tr>
      <th>#</th>
      <th>SSID</th>
      <th class="bssid">BSSID</th>
      <th>Signal</th>
      <th>Ch</th>
    </tr>
    {% for n in networks %}
    <tr {% if n.ssid == current_network %}class="connected"{% endif %}>
      <td>{{ loop.index }}</td>
      <td>
        {{ n.ssid or "Hidden" }}
        {% if n.ssid == current_network %}✓{% endif %}
      </td>
      <td class="bssid">{{ n.bssid }}</td>
      <td>
        {{ n.signal }}
        {% if n.signal != "?" and n.signal != "N/A" %}
        {% set sig_val = n.signal.split()[0]|int %}
        {% set sig_pct = ((sig_val + 100) * 100 / 50)|int %}
        {% set sig_class = "weak" if sig_val < -70 else ("medium" if sig_val < -55 else "strong") %}
        <div class="signal-bar">
          <div class="signal-fill {{ sig_class }}" style="width: {{ [sig_pct, 100]|min }}%"></div>
        </div>
        {% endif %}
      </td>
      <td>{{ n.channel if n.channel != "?" else "-" }}</td>
    </tr>
    {% endfor %}
  </table>

  <div style="margin-top: 20px; font-size: 11px; color: #64748b; text-align: center;">
    Auto-refresh every 15 seconds | Cache: {{ cache_age }}s old
  </div>
</body>
</html>
"""

SPEEDTEST_HTML = """
<!doctype html>
<html>
<head>
  <title>Speed Test - Raspberry Pi</title>
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <style>
    body { 
      font-family: Arial, sans-serif; 
      background: #0f172a; 
      color: white; 
      padding: 20px;
      margin: 0;
      display: flex;
      justify-content: center;
      align-items: center;
      min-height: 100vh;
    }
    .container {
      max-width: 500px;
      width: 100%;
      background: #1e293b;
      padding: 30px;
      border-radius: 12px;
      box-shadow: 0 4px 20px rgba(0,0,0,0.3);
    }
    h1 { 
      color: #38bdf8; 
      text-align: center;
      margin-top: 0;
    }
    .result-box {
      background: #0f172a;
      padding: 20px;
      border-radius: 8px;
      margin: 20px 0;
      text-align: center;
    }
    .speed {
      font-size: 48px;
      font-weight: bold;
      color: #22c55e;
      margin: 10px 0;
    }
    .label {
      color: #94a3b8;
      font-size: 14px;
      text-transform: uppercase;
      letter-spacing: 1px;
    }
    .size-info {
      color: #64748b;
      font-size: 12px;
      margin-top: 5px;
    }
    button {
      width: 100%;
      background: #3b82f6;
      color: white;
      border: none;
      padding: 15px;
      border-radius: 8px;
      font-size: 16px;
      cursor: pointer;
      margin: 10px 0;
      transition: background 0.3s;
    }
    button:hover {
      background: #2563eb;
    }
    button:disabled {
      background: #475569;
      cursor: not-allowed;
    }
    .progress {
      width: 100%;
      height: 8px;
      background: #334155;
      border-radius: 4px;
      margin: 15px 0;
      overflow: hidden;
    }
    .progress-bar {
      height: 100%;
      background: #22c55e;
      width: 0%;
      transition: width 0.3s;
    }
    .status {
      text-align: center;
      color: #94a3b8;
      margin: 10px 0;
      min-height: 20px;
    }
    .back-link {
      text-align: center;
      margin-top: 20px;
    }
    .back-link a {
      color: #38bdf8;
      text-decoration: none;
    }
  </style>
</head>
<body>
  <div class="container">
    <h1>⚡ Speed Test</h1>

    <div class="result-box">
      <div class="label">Download Speed</div>
      <div class="speed" id="download-speed">-- Mbps</div>
      <div class="size-info" id="download-size"></div>
    </div>

    <div class="result-box">
      <div class="label">Upload Speed</div>
      <div class="speed" id="upload-speed">-- Mbps</div>
      <div class="size-info" id="upload-size"></div>
    </div>

    <div class="progress">
      <div class="progress-bar" id="progress"></div>
    </div>

    <div class="status" id="status"></div>

    <button id="start-btn" onclick="runSpeedTest()">Start Speed Test</button>

    <div class="back-link">
      <a href="/">← Back to WiFi Dashboard</a>
    </div>
  </div>

  <script>
    async function runSpeedTest() {
      const btn = document.getElementById('start-btn');
      const status = document.getElementById('status');
      const progress = document.getElementById('progress');
      const downloadSpeed = document.getElementById('download-speed');
      const uploadSpeed = document.getElementById('upload-speed');
      const downloadSizeInfo = document.getElementById('download-size');
      const uploadSizeInfo = document.getElementById('upload-size');

      btn.disabled = true;
      downloadSpeed.textContent = '-- Mbps';
      uploadSpeed.textContent = '-- Mbps';
      downloadSizeInfo.textContent = '';
      uploadSizeInfo.textContent = '';

      // Get random file sizes
      status.textContent = 'Preparing test...';
      const sizeResponse1 = await fetch('/speedtest/size');
      const downloadSizeMB = (await sizeResponse1.json()).size_mb;

      const sizeResponse2 = await fetch('/speedtest/size');
      const uploadSizeMB = (await sizeResponse2.json()).size_mb;

      // Test Download
      status.textContent = `Testing download speed (${downloadSizeMB}MB)...`;
      progress.style.width = '25%';

      const downloadStart = performance.now();
      const downloadResponse = await fetch(`/speedtest/download/${downloadSizeMB}`);
      const downloadBlob = await downloadResponse.blob();
      const downloadEnd = performance.now();

      const downloadTime = (downloadEnd - downloadStart) / 1000; // seconds
      const downloadMbps = ((downloadBlob.size * 8) / (downloadTime * 1000000)).toFixed(2);
      downloadSpeed.textContent = downloadMbps + ' Mbps';
      downloadSizeInfo.textContent = `${downloadSizeMB}MB in ${downloadTime.toFixed(2)}s`;

      progress.style.width = '50%';

      // Wait a bit
      await new Promise(r => setTimeout(r, 500));

      // Test Upload
      status.textContent = `Testing upload speed (${uploadSizeMB}MB)...`;
      progress.style.width = '75%';

      const uploadData = new Blob([new ArrayBuffer(uploadSizeMB * 1024 * 1024)]);
      const uploadStart = performance.now();
      await fetch('/speedtest/upload', {
        method: 'POST',
        body: uploadData
      });
      const uploadEnd = performance.now();

      const uploadTime = (uploadEnd - uploadStart) / 1000; // seconds
      const uploadMbps = ((uploadData.size * 8) / (uploadTime * 1000000)).toFixed(2);
      uploadSpeed.textContent = uploadMbps + ' Mbps';
      uploadSizeInfo.textContent = `${uploadSizeMB}MB in ${uploadTime.toFixed(2)}s`;

      progress.style.width = '100%';
      status.textContent = 'Test complete!';

      setTimeout(() => {
        btn.disabled = false;
        status.textContent = '';
        progress.style.width = '0%';
      }, 2000);
    }
  </script>
</body>
</html>
"""

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)