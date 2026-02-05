# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Single-file Flask web application serving as a Raspberry Pi WiFi dashboard with browser-based speed testing. Designed for low-resource devices (Pi Zero W).

## Commands

```bash
# Install dependencies (using uv)
uv sync

# Run the application
python speedtest.py
# Serves at http://0.0.0.0:5000

# Test upload endpoint
dd if=/dev/zero bs=1M count=10 | curl -X POST --data-binary @- http://localhost:5000/speedtest/upload
```

To enable Flask debug mode, set `debug=True` in the `if __name__ == "__main__"` block.

## Architecture

**Single-file design** (`speedtest.py`) - intentionally monolithic for Pi simplicity. Do not split into multiple files unless explicitly requested.

### Key Components

- **WiFi scanning** (`scan_wifi()`): Calls `sudo iw dev <IFACE> scan`, parses output for SSID, BSSID, signal, channel, frequency. Uses 10-second cache to reduce system load. Limits to 30 networks for Pi Zero memory constraints.
- **System info**: `get_temp()` uses `vcgencmd`, `get_memory()` uses `free -m`, `get_current_network()` uses `iwgetid`
- **Embedded templates**: `HTML` and `SPEEDTEST_HTML` string constants (no external template files)

### Routes

- `GET /` - Dashboard with WiFi networks and system stats
- `GET /speedtest` - Speed test UI
- `GET /speedtest/size` - Returns random MB size (10-100) as JSON
- `GET /speedtest/download/<int:size_mb>` - Streams binary payload
- `POST /speedtest/upload` - Receives upload data, returns byte count

### Configuration

- `IFACE = "wlan0"` - Wireless interface name
- `CACHE_DURATION = 10` - Cache TTL in seconds
- `scan_cache` - Global cache dict for WiFi scan results

## Platform Requirements

Required system binaries: `iw`, `iwgetid`, `vcgencmd` (Pi-specific), `free`

WiFi scanning requires `sudo` privileges. On non-Pi systems, mock these binaries or handle gracefully.

## Testing

No test suite exists. When writing tests:
- Mock `subprocess.check_output` for `scan_wifi()`, `get_temp()`, `get_memory()`
- Do not call actual system commands in tests
