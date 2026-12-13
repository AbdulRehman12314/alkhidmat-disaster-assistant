# Deployment guide (Linux server)

## 1. Requirements

- Linux server (Ubuntu 22.04 or later)
- 4 GB RAM minimum (the embedding model needs about 1 GB)
- Docker and Docker Compose, or Python 3.11 with pip
- Outbound HTTPS to the LLM provider

## 2. Option A — Docker (recommended)

```bash
git clone <repo> alkhidmat-assistant && cd alkhidmat-assistant
cp .env.example .env
nano .env                     # add GEMINI_API_KEY / GROQ_API_KEY, set ADMIN_TOKEN
docker compose up -d --build
docker compose logs -f assistant
```

Open `http://SERVER_IP:8000`. The admin page is `/admin`.

The first build downloads the embedding model, so it takes several minutes.
`knowledge_base/` and `data/` are host folders. They survive a rebuild.

## 3. Option B — plain Python

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m scripts.build_kb
python -u server.py
```

Put it behind systemd or `nohup`. Use Nginx as a reverse proxy (below).

When you run uvicorn directly, keep the two proxy headers so the rate limit
sees the real client address:

```bash
python -m uvicorn server:app --host 127.0.0.1 --port 8000 \
  --proxy-headers --forwarded-allow-ips 127.0.0.1
```

## 4. HTTPS with Nginx

A ready config is in `deploy/nginx.conf`. It has HTTP-to-HTTPS redirect, TLS,
security headers, a 5 requests/second limit per IP on `/chat`, and the
`X-Forwarded-For` header that the app needs for per-user rate limits.

```bash
sudo cp deploy/nginx.conf /etc/nginx/sites-available/alkhidmat.conf
sudo nano /etc/nginx/sites-available/alkhidmat.conf   # set the domain
sudo ln -s /etc/nginx/sites-available/alkhidmat.conf /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl reload nginx
sudo certbot --nginx -d assistant.example.org          # get the certificate
```

The app must not be reachable directly on port 8000 from the internet. Close
the port in the firewall (`ufw deny 8000`) so every request passes Nginx.

Minimal version of the same config:

```nginx
server {
    listen 80;
    server_name assistant.example.org;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl;
    server_name assistant.example.org;
    ssl_certificate     /etc/letsencrypt/live/assistant.example.org/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/assistant.example.org/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_read_timeout 120s;   # LLM answers can take 20-40 s
    }
}
```

Get a certificate with `certbot --nginx -d assistant.example.org`.

## 5. Environment settings

| Variable | Meaning |
| --- | --- |
| `GEMINI_API_KEY` | Primary LLM key |
| `GROQ_API_KEY`, `GROQ_API_KEYS` | Fallback keys, comma separated |
| `LLM_MODEL`, `GROQ_MODEL` | Model names |
| `LLM_TIMEOUT_MS` | Stop a stuck model call (default 45000) |
| `ADMIN_TOKEN` | Admin role: read and write. Keep it long and random |
| `VIEWER_TOKEN` | Optional viewer role: read only. Leave empty to disable |
| `RATE_LIMIT_PER_HOUR` | Chat requests per IP per hour |
| `CORS_ORIGINS` | Allowed origins, comma separated. Use the real domain in production |
| `API_HOST`, `API_PORT` | Bind address |

If `ADMIN_TOKEN` is empty, the server creates a random one in
`data/admin_token.txt` at the first start.

## 6. Backups

Use the admin button **Create backup now**, or copy these paths on a schedule:

- `knowledge_base/` — approved documents
- `data/vectors.db` — search index (can be rebuilt)
- `data/app.db` — documents, audit log, usage

Example nightly cron job:

```
0 2 * * * cd /opt/alkhidmat-assistant && docker compose exec -T assistant \
  python -c "import storage; print(storage.create_backup())"
```

Copy `data/backups/` to another machine. Test a restore before go-live.

## 7. Restore

```bash
docker compose down
cp -r data/backups/<stamp>/knowledge_base/. knowledge_base/
cp data/backups/<stamp>/vectors.db data/vectors.db
cp data/backups/<stamp>/app.db data/app.db
docker compose up -d
```

## 8. Load check

```bash
python scripts/load_test.py --users 5 --requests 10
```

It sends greeting questions, so it does not use LLM quota. For a real
load test, raise `RATE_LIMIT_PER_HOUR` first.
