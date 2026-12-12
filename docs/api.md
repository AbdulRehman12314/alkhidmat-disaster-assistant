# API reference

Base URL: `http://SERVER:8000`. All bodies are JSON.

## Public

### POST /chat

```json
{"message": "How much does a shelter tent cost?", "session_id": "abc", "debug": false}
```

Response:

```json
{
  "answer": "A shelter tent costs PKR 25,000 [disaster_services_and_stats.txt].",
  "sources": ["disaster_services_and_stats.txt"],
  "chunks": [{"source_file": "...", "section": "...", "score": 0.82, "text": "..."}],
  "images": ["svc_shelter-homes.png"]
}
```

Status codes: `200` ok, `400` empty or too long, `500` server error.
`debug: true` adds a `debug` object with the search queries, retrieved
chunks and the packed context.

### GET /health

```json
{"status": "ok", "index_built": true, "llm_configured": true, "admin_configured": true}
```

### GET /api/status

Secret-free health data used by the IT page. Returns `503` when the index is
missing or empty: uptime, index chunks, documents, usage, database paths,
last backup.

## Admin (header `X-Admin-Token: <token>`)

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/api/admin/login` | Check the token |
| GET | `/api/admin/documents` | List documents with status and version |
| POST | `/api/admin/documents` | Upload a file (`multipart/form-data`, field `file`); then reindex |
| DELETE | `/api/admin/documents/{name}` | Archive a file; then reindex |
| POST | `/api/admin/reindex` | Rebuild the whole index |
| GET | `/api/admin/unanswered` | Open unanswered questions |
| POST | `/api/admin/unanswered/{id}/resolve` | Mark one resolved |
| GET | `/api/admin/audit` | Latest 200 audit entries |
| GET | `/api/admin/stats` | Usage, database and index counters |
| POST | `/api/admin/backup` | Copy index, database and knowledge base |

Errors: `401` missing or wrong token, `400` rejected file, `404` not found,
`500` failure, `503` admin token not configured.

## Example

```bash
TOKEN=$(cat data/admin_token.txt)
curl -H "X-Admin-Token: $TOKEN" http://localhost:8000/api/admin/stats
curl -F "file=@knowledge_base/new_report.pdf" \
     -H "X-Admin-Token: $TOKEN" http://localhost:8000/api/admin/documents
```
