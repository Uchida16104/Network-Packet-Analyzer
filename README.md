# Network Packet Analyzer

A single-file HTML dashboard hosted on Vercel, backed by Django and a persistent Scapy capture agent on an authorized Linux host.

## Important operating model

- `frontend/index.html` is the only frontend application source file. HTMX, Alpine.js, hyperscript, TailwindCSS, Chart.js and Motion are loaded from pinned browser CDNs; EaseMotionCSS-style easing utilities are implemented locally in the same HTML file.
- Vercel serves the static frontend.
- Django runs as a long-lived service on a Linux VPS.
- Scapy runs in a separate systemd service on the same VPS.
- The capture agent stores protocol metadata and selected header fields, not raw packet payloads.
- Use only on networks and interfaces you own or are explicitly authorized to monitor.

A Vercel serverless function or ordinary static site cannot sniff packets from the VPS or from the visitor's device. The Scapy agent captures only traffic visible to the Linux host's selected interface.

## Project structure

```text
network-packet-analyzer/
├── frontend/
│   ├── index.html
│   └── vercel.json
├── backend/
│   ├── manage.py
│   ├── requirements.txt
│   ├── .env.example
│   ├── config/
│   └── analyzer/
└── deploy/
    ├── Caddyfile
    ├── network-analyzer-api.service
    └── network-analyzer-capture.service
```

## 1. Requirements

- Ubuntu 24.04 LTS VPS (or another supported Linux distribution).
- A network interface on that host carrying traffic you are authorized to inspect.
- A domain or subdomain for the API, for example `api.example.com`.
- A Vercel account and a GitHub repository.
- Python 3.12 or newer supported by the selected Django release.
- A firewall allowing inbound TCP 22 and 80/443; do not expose port 8000 publicly.

A VPS provider may restrict packet capture or raw sockets. Confirm that its terms and network configuration permit authorized packet capture.

## 2. Deploy the backend on Ubuntu

Connect to your VPS:

```bash
ssh YOUR_USER@YOUR_SERVER_IP
```

Update the system and install dependencies:

```bash
sudo apt update
sudo apt upgrade -y
sudo apt install -y python3 python3-venv python3-pip git curl ufw caddy libpcap-dev
```

Create a dedicated unprivileged account:

```bash
sudo useradd --system --create-home --home-dir /opt/network-packet-analyzer --shell /usr/sbin/nologin netanalyzer
sudo mkdir -p /opt/network-packet-analyzer
sudo chown -R netanalyzer:netanalyzer /opt/network-packet-analyzer
```

Copy or clone this repository into `/opt/network-packet-analyzer`. For example:

```bash
sudo -u netanalyzer git clone YOUR_GITHUB_REPOSITORY_URL /opt/network-packet-analyzer
```

If the directory already exists, clone into a temporary directory and copy the project contents, or use `git pull` from the existing repository.

Create a virtual environment and install packages:

```bash
cd /opt/network-packet-analyzer/backend
sudo -u netanalyzer python3 -m venv /opt/network-packet-analyzer/venv
sudo -u netanalyzer /opt/network-packet-analyzer/venv/bin/pip install --upgrade pip
sudo -u netanalyzer /opt/network-packet-analyzer/venv/bin/pip install -r requirements.txt
```

Create the production environment file:

```bash
sudo cp .env.example .env
sudo chown netanalyzer:netanalyzer .env
sudo chmod 600 .env
```

Generate secrets:

```bash
openssl rand -hex 48
openssl rand -hex 32
```

Edit `.env`:

```bash
sudo nano /opt/network-packet-analyzer/backend/.env
```

Set at least:

```dotenv
DJANGO_SECRET_KEY=PASTE_FIRST_RANDOM_VALUE
DEBUG=False
ALLOWED_HOSTS=api.example.com
API_KEY=PASTE_SECOND_RANDOM_VALUE
CORS_ALLOWED_ORIGINS=https://YOUR-VERCEL-DOMAIN.vercel.app
CAPTURE_INTERFACES=
```

Replace the example domain names with your real domains. `CAPTURE_INTERFACES` can be set to a comma-separated allowlist, such as `ens3`; leaving it empty allows the API to list interfaces detected by Scapy. Restricting this value is recommended.

## 3. Initialize Django

```bash
cd /opt/network-packet-analyzer/backend
sudo -u netanalyzer /opt/network-packet-analyzer/venv/bin/python manage.py check
sudo -u netanalyzer /opt/network-packet-analyzer/venv/bin/python manage.py migrate
```

List available interfaces:

```bash
sudo -u netanalyzer /opt/network-packet-analyzer/venv/bin/python -c "from scapy.all import get_if_list; print('\n'.join(get_if_list()))"
```

Choose an interface that actually receives the traffic you are authorized to inspect. On a cloud VPS, this is usually the virtual network interface, not the interface on your personal computer.

## 4. Install systemd services

Copy the service files:

```bash
sudo cp /opt/network-packet-analyzer/deploy/network-analyzer-api.service /etc/systemd/system/
sudo cp /opt/network-packet-analyzer/deploy/network-analyzer-capture.service /etc/systemd/system/
```

Reload systemd and start the API and capture agent:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now network-analyzer-api
sudo systemctl enable --now network-analyzer-capture
```

Check their status:

```bash
sudo systemctl status network-analyzer-api
sudo systemctl status network-analyzer-capture
```

Read logs:

```bash
sudo journalctl -u network-analyzer-api -f
sudo journalctl -u network-analyzer-capture -f
```

The capture service receives only `CAP_NET_RAW`, rather than running as root. If the VPS kernel, container, or provider blocks raw packet sockets, capture will fail; changing Python code cannot override that infrastructure restriction.

## 5. Configure HTTPS with Caddy

Point the DNS `A` record for `api.example.com` to your VPS public IP. If using IPv6, configure the corresponding `AAAA` record too.

Edit the Caddyfile:

```bash
sudo nano /etc/caddy/Caddyfile
```

Use:

```caddyfile
api.example.com {
    encode zstd gzip
    reverse_proxy 127.0.0.1:8000
}
```

Validate and restart Caddy:

```bash
sudo caddy validate --config /etc/caddy/Caddyfile
sudo systemctl reload caddy
```

Allow SSH and HTTPS:

```bash
sudo ufw allow OpenSSH
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable
sudo ufw status
```

Do not open TCP port 8000 to the public internet.

Test:

```bash
curl https://api.example.com/api/health/
```

Expected response:

```json
{"ok":true,"service":"network-packet-analyzer"}
```

## 6. Deploy the frontend to Vercel

1. Push the repository to GitHub.
2. Open https://vercel.com/new.
3. Import the GitHub repository.
4. Set **Root Directory** to `frontend`.
5. Select **Other** as the framework preset, if prompted.
6. Leave the build command empty.
7. Deploy.

The frontend consists of `frontend/index.html`; `frontend/vercel.json` contains static-site response headers.

## 7. Connect the frontend

Open the deployed Vercel website.

In the connection settings:

- API Base URL: `https://api.example.com`
- API Key: the value assigned to `API_KEY` in the backend `.env`.

Save the settings and test the connection.

The key is stored in the browser's local storage. Do not use a shared browser or publish the key in source code. Rotate it if exposed.

## 8. Start an authorized capture

1. Select an interface from the interface list.
2. Confirm that you are authorized to monitor it.
3. Press **Start Capture**.
4. Wait for the first packets.
5. Search and filter the packet table.
6. Select a packet to inspect its extracted header details.
7. Export packet metadata as CSV when needed.
8. Press **Stop Capture** when finished.

## 9. API reference

All endpoints except health require `X-API-Key`.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/health/` | Health check |
| GET | `/api/status/` | Capture and database status |
| GET | `/api/interfaces/` | Available interfaces |
| POST | `/api/capture/start/` | Start capture |
| POST | `/api/capture/stop/` | Stop capture |
| GET | `/api/packets/` | Packet history |
| GET | `/api/stats/` | Last 60 seconds of statistics |
| GET | `/api/export.csv` | Export metadata as CSV |

Start request:

```json
{
  "interface": "ens3",
  "authorized": true
}
```

Example:

```bash
curl -X POST https://api.example.com/api/capture/start/ \
  -H "X-API-Key: YOUR_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"interface":"ens3","authorized":true}'
```

## 10. Operational limitations

- The VPS sees only packets delivered to its own network interface. It does not automatically see all traffic on your home LAN, Wi-Fi, or another computer.
- A cloud provider may filter traffic or disallow packet capture.
- SQLite is intended for a small single-host deployment and modest capture rates. For sustained high-volume capture, migrate to PostgreSQL and use a bounded asynchronous ingestion pipeline.
- This implementation retains at most approximately 5,000 recent records during normal capture cleanup. It does not store packet payloads or generate PCAP files.
- DNS details are limited to fields Scapy can dissect from visible packets.
- HTTPS application contents remain encrypted; this analyzer does not decrypt TLS.
- This is a practical starter implementation, not a certified intrusion-detection system or a substitute for a hardened production network-monitoring stack.

## 11. Troubleshooting

### API returns 401

Check that the browser API key exactly matches `API_KEY` in the backend `.env`, then restart the API service:

```bash
sudo systemctl restart network-analyzer-api
```

### API returns 503

The API key is not configured on the server. Set `API_KEY` and restart Django.

### Browser reports a CORS error

Ensure `CORS_ALLOWED_ORIGINS` contains the exact Vercel origin, including `https://` and without a trailing slash. Restart the API service.

### No packets appear

Check:

```bash
sudo journalctl -u network-analyzer-capture -n 100 --no-pager
```

Verify the selected interface and whether the VPS provider permits packet capture. Also check whether the interface is receiving traffic.

### Capture agent cannot open a socket

Check systemd capabilities:

```bash
sudo systemctl show network-analyzer-capture -p AmbientCapabilities -p CapabilityBoundingSet
```

The service is configured with `CAP_NET_RAW`. Do not solve this by running the entire Django application as root.

### Restart both services

```bash
sudo systemctl restart network-analyzer-api
sudo systemctl restart network-analyzer-capture
```
