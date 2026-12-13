---
title: Alkhidmat Disaster Assistant
emoji: 🛟
colorFrom: green
colorTo: blue
sdk: docker
app_port: 7860
pinned: false
---

# Alkhidmat Disaster Management Assistant

A retrieval-augmented generation (RAG) assistant for Alkhidmat Foundation Pakistan's
Disaster Management program. It answers questions about disaster relief services,
emergency response, shelters, ration packages, response hubs, volunteering, training,
donations and contacts. Answers come only from the local knowledge base, which was
scraped from the official sites [alkhidmat.org](https://alkhidmat.org) and
[alkhidmat.com](https://alkhidmat.com).

## Project status

Last full check on 2026-12-13:

- API and security tests: 18 passed, 0 failed.
- Loader checks (TXT, MD, CSV, JSON, HTML, PDF): 6 passed, 0 failed.
- Answer evaluation: 10 of 10 questions passed.

Not yet checked: the Docker image build and the Nginx HTTPS setup. Both need a
Linux server with Docker. See [Known limits](#known-limits).

## Features

- **Hybrid retrieval** — local `sentence-transformers` embeddings + BM25 keyword
  search, merged with Reciprocal Rank Fusion.
- **Multi-query retrieval** — a multi-part, broad or follow-up question becomes up to
  four search queries. The results are fused, and near-duplicate chunks are dropped.
  This lets one answer combine several documents.
- **Source-aware context** — each chunk keeps its file name, URL, section, page number,
  publication date and chunk id. The context sent to the model keeps these headers.
- **Ingestion** — TXT, MD, CSV (one record per row), JSON (one record per item), HTML
  and PDF (one record per page).
- **Optional cross-encoder reranking** — off by default (`USE_RERANKER=1` to enable).
- **Fast paths (no LLM call)** — greetings, farewells, meta questions,
  prompt-injection refusals, an **emergency path** (tells the user to call Rescue 1122
  first), and a curated FAQ lookup (`knowledge_base/disaster_faqs.csv`).
- **Bilingual** — answers in English or Roman Urdu, matching the user.
- **Service images** — answers about shelter, ration, hubs or volunteers show the
  matching Alkhidmat image.
- **Short-term memory** — last ~10 messages per browser session.
- **LLM failover** — Gemini first, then a rotating pool of Groq keys.
- **Rate limiting** — per-IP hourly limit (`RATE_LIMIT_PER_HOUR`).
- **Admin dashboard** (`/admin`) — upload, archive and re-index documents, review unanswered questions, audit log, usage stats, one-click backup. Token protected.
- **IT status page** (`/status`) — uptime, index health, response times, failures, database sizes, last backup.
- **Audit and review trail** — staff actions and unanswered questions go to `data/app.db`.
- FastAPI backend, a browser chat page with the Alkhidmat theme, an embeddable widget and a diagnostics page.

## Setup

```bash
py -m venv .venv
.venv\Scripts\activate          # Windows PowerShell: .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
cp .env.example .env            # then add your API keys
```

Get keys from [Google AI Studio](https://aistudio.google.com/app/apikey) and
[Groq Console](https://console.groq.com). Never commit `.env`.

## Build the knowledge index

```bash
python -m scripts.build_kb
```

Rebuild after any change inside `knowledge_base/`. The index is stored at
`data/vectors.db` and is not committed.

## Run

```bash
python server.py
```

- `http://localhost:8000` — chat page
- `http://localhost:8000/admin` — admin dashboard (needs the admin token)
- `http://localhost:8000/status` — IT monitoring page
- `GET /health` — service and index status
- `GET /api/status` — health data for monitoring (no secrets)
- `POST /chat` — `{"message": "...", "session_id": "...", "debug": false}`
- `GET /debug` — retrieval diagnostics page (staff token needed for data)
- `GET /widget.js` — embeddable widget script

### Admin sign-in

Set `ADMIN_TOKEN` in `.env`, or leave it empty: the first start writes a random
token to `data/admin_token.txt`. Paste that token on the `/admin` page. Full API:
[`docs/api.md`](docs/api.md). Do not ship the default setup to the internet without
HTTPS and a long token.

`ADMIN_TOKEN` gives the admin role: read and write. Set `VIEWER_TOKEN` as well
to add a read-only role for the dashboards. Debug data needs one of the two
tokens. Ten failed logins lock an IP out for 10 minutes.

## Diagnostics and evaluation

`GET /debug` shows, for one question: the search queries, the retrieved chunks with
scores, the sources and the exact context sent to the model. Use it to see if a wrong
answer comes from retrieval or from generation. Chat logs go to `data/chat_log.md`.

```bash
python -m scripts.test_questions   # run the 10 evaluation questions
```

The report is saved to `data/eval_results.md` (`--tag before` or `--tag after` keeps
separate files).

## Tests and load check

```bash
python tests/test_api.py                       # API, admin security, citations
python scripts/check_loaders.py                # PDF, JSON, HTML, CSV, TXT, MD loaders
python scripts/load_test.py --users 5 --requests 10
```

`tests/test_api.py` needs no language model and no pytest. It covers health,
public pages, empty and long messages, admin auth (401 without a token),
document listing, upload rejection, citation filtering and injection blocking.

`scripts/check_loaders.py` writes one small sample file of each type to a
temporary folder and runs the real loaders on it. It does not touch
`knowledge_base/`. Use it after you change a loader.

## Real user questions

`test/questions.txt` holds 15 questions written the way real callers ask them.
Each question covers one topic: shelter, food, response time, response hubs,
volunteering, training, donations, Zakat, receipts, head office contacts,
regional offices, medical camps, water and hygiene, livestock, and the 2025
floods with Palestine support. Use them to test the assistant by hand, or copy
them into `scripts/test_questions.py` to score the answers.

## Project layout

```text
.
├── config.py                 # settings + admin token
├── rag_engine.py             # indexing, retrieval, generation, fast paths
├── server.py                 # FastAPI backend, logging, rate limiting
├── admin_api.py              # admin and monitoring endpoints
├── security.py               # admin token check
├── storage.py                # SQLite: documents, audit, unanswered, usage, backups
├── knowledge_base/           # source documents + disaster_faqs.csv
│   └── archived/             # documents removed from the live base
├── scripts/
│   ├── build_kb.py           # rebuild the vector index
│   ├── check_loaders.py      # check the PDF, JSON, HTML, CSV, TXT, MD loaders
│   ├── load_test.py          # small parallel load check
│   ├── scrape_kb.py          # scrape alkhidmat.org / alkhidmat.com into JSON
│   ├── scrape_images.py      # download logos and disaster images
│   ├── fill_js_pages.py      # fill JS-rendered pages through the site API
│   ├── test_questions.py     # evaluation questions and pass/fail checks
│   └── data_scraped/         # raw scraped JSON (source data)
├── tests/
│   └── test_api.py           # API, admin and citation checks
├── test/
│   └── questions.txt         # 15 real user questions, one topic each
├── docs/
│   ├── architecture.md       # how the system works
│   ├── api.md                # endpoint reference
│   ├── deployment.md         # Linux, Docker, Nginx, HTTPS, backups
│   ├── security.md           # controls and open items
│   └── user_manual.md        # chat, admin and status page guide
├── static/
│   ├── images/               # disaster service images and banner
│   └── logos/                # Alkhidmat logo
├── ui/
│   ├── chat.html             # chat page
│   ├── admin.html            # admin dashboard
│   ├── status.html           # IT monitoring page
│   ├── debug.html            # retrieval diagnostics page
│   └── widget.js             # embeddable widget
├── data/                     # index, app database, logs, backups (not committed)
├── Dockerfile
├── docker-compose.yml
└── requirements.txt
```

## Docker

```bash
docker compose up -d --build
```

The container mounts `knowledge_base/`, `data/` and `static/` from the host, so
documents and logs survive a rebuild. Full server, HTTPS and backup steps:
[`docs/deployment.md`](docs/deployment.md).

## Documentation

- [Architecture](docs/architecture.md)
- [API reference](docs/api.md)
- [Deployment](docs/deployment.md)
- [Security](docs/security.md)
- [User manual](docs/user_manual.md)

## Embedding the widget

Add this before `</body>` on a page where you are allowed to embed the assistant:

```html
<script src="https://YOUR-SERVER/widget.js" data-api="https://YOUR-SERVER"></script>
```

## Refresh the data

```bash
python scripts/scrape_kb.py       # re-scrape both sites
python scripts/scrape_images.py   # re-download images
python -m scripts.build_kb        # rebuild the index
```

## Data sources

All knowledge comes from public official pages: the Disaster Management program page,
ways of giving, volunteer pages, regional offices, FAQs and blog news on
alkhidmat.org and alkhidmat.com. Check time-sensitive facts (prices, phone numbers,
bank details) on the official sites before you rely on them.

## Known limits

- The Docker image and the Nginx HTTPS setup are written but were not run on
  this machine, because Docker is not installed here. Test them on the Linux
  server before go-live.
- The index and logs in `data/` are not committed. Run `python -m scripts.build_kb`
  after a fresh clone.
- Access uses one shared token per role (admin, viewer). There are no per-user
  accounts yet.
- `scripts/check_loaders.py` uses small sample files. It shows that the loaders
  work, not how well a large real PDF is split.
- The chat is only as good as the knowledge base. Prices, phone numbers and bank
  details change, so check them on the official sites.

## License

No license is specified. All rights remain with Alkhidmat Foundation Pakistan and the
respective rights holders.
