# Copilot instructions for this repository

This is a small single-file Flask app that provides a Raspberry Pi WiFi dashboard and a simple browser-based speed test.

Key facts (big picture):
- Single entry point: `speedtest.py` — a self-contained Flask app that serves both the dashboard and speed-test pages.
- Templates are embedded as string constants: `HTML` and `SPEEDTEST_HTML` inside `speedtest.py`.
- Network scanning and system data are collected via subprocess calls (requires platform tools and often root): `iw dev <IFACE> scan`, `iwgetid`, `vcgencmd`, and `free`.

Important files to inspect:
- [speedtest.py](speedtest.py) — main app, routes, templates, and constants (`IFACE`, `CACHE_DURATION`, `scan_cache`).

Endpoints and examples (useful for tests and agent actions):
- `/` — dashboard (renders `HTML`).
- `/speedtest` — speed test UI (renders `SPEEDTEST_HTML`).
- `/speedtest/size` — returns a JSON random size for tests.
- `/speedtest/download/<int:size_mb>` — streams a binary payload of `size_mb` MB.
- `/speedtest/upload` (POST) — receives binary upload and returns byte count.

Developer workflows and commands:
- Run locally: `python speedtest.py` (default host `0.0.0.0`, port `5000`).
- For live WiFi scanning the app spawns `sudo iw dev <IFACE> scan`. Either run the app under an account with sudo rights or run the scan commands separately for development.
- To change the wireless interface, edit the `IFACE` variable near the top of `speedtest.py` or provide a local dev variation of the file.
- To enable Flask debug mode while developing, set `debug=True` in the `if __name__ == "__main__"` block.

Project-specific patterns and constraints:
- Single-file layout: modify `speedtest.py` directly; templates are not external files.
- Caching: `scan_cache` + `CACHE_DURATION` (default 10s) — agents should respect that when simulating repeated scans.
- Pi constraints: the code limits listed networks to the top 30 (`nets = nets[:30]`) for low-memory devices.
- Signal parsing: `scan_wifi()` parses `iw` output and fills `ssid`, `bssid`, `signal`, `channel`, `freq` — be conservative when transforming or testing these values.

Integration & permissions notes:
- Requires `Flask` (ensure the virtualenv or system Python has it installed).
- The scanning endpoints rely on system binaries: `iw`, `iwgetid`, `vcgencmd`, `free`. These may be missing on non-Raspberry Pi systems; handle gracefully in generated code or tests.
- Scanning uses `sudo` and a timeout; tests that exercise `scan_wifi()` should mock `subprocess.check_output` rather than call system commands.

Testing + debugging guidance for agents:
- Prefer unit tests that mock `subprocess` outputs for `scan_wifi()`, `get_temp()`, and `get_memory()`.
- When running the app locally for manual checks, use a Pi or provide stubs for missing binaries.
- Example upload test (curl):

```
dd if=/dev/zero bs=1M count=10 | curl -X POST --data-binary @- http://localhost:5000/speedtest/upload
```

What the agent should avoid changing:
- Do not split the repo into multiple files unless explicitly requested; this project is intentionally single-file.
- Do not remove or alter the subprocess calls without providing a safe mock alternative or configuration flag.

If anything here is unclear or you'd like more examples (unit tests, CI steps, or a minimal requirements file), tell me which area to expand and I'll iterate.
