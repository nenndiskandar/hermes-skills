# Speedtest Methods and Endpoints

## Default speedtest.net via speedtest-cli
- Tool: `speedtest-cli` (v2.1.3), installed in `/root/.hermes/venv/bin/`
- Command: `/root/.hermes/venv/bin/speedtest --simple --bytes`
- Behavior: auto-selects server, multi-connection by default
- Observed results: download 1.34–6.99 Mbyte/s, upload 0.73–1.99 Mbyte/s, ping 89–221 ms

## Custom ISP endpoint (CBN Jakarta)
- Endpoint: `https://cbn.speedtestcustom.com/result/<uuid>`
- Observed results: download 45.9 Mbps, upload 23.0 Mbps, ping 49 ms, jitter 138 ms
- Notes: different endpoint, different methodology — numbers not directly comparable to speedtest.net

## Multi-connection test
- speedtest-cli does not support `--multi`. Default mode already uses multiple connections.
- For single-connection baseline, use `--single`.

## Browser-based test
- Open `https://speedtest.net` in browser, click "Go".
- Auto-selects nearest server; multi-thread by design.

## Interpretation guidance
- Ping, jitter, and throughput all depend on server load, path, and time-of-day.
- Custom ISP endpoints often report higher numbers than speedtest.net default servers.
- Record endpoint + server ID alongside any number you report to the user.