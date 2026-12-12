# Architecture

## What runs today

```
Browser (chat.html / widget.js)
        |
        v
FastAPI  server.py
  POST /chat  ->  rag_engine.ask()
                      |
                      +-- query rewrite + query expansion
                      +-- hybrid search: BM25 + embeddings, RRF merge
                      +-- dedupe, pack context with source metadata
                      +-- LLM (Gemini, Groq fallback) with timeout
                      +-- citation filter (_clean_answer)
        |
        +-- GET /api/status  -> IT dashboard (status.html)
        +-- /api/admin/*     -> admin dashboard (admin.html), token protected
        |
        v
  data/vectors.db  (SQLite + embeddings, 51 chunks)
  data/app.db      (documents, audit log, unanswered, usage)
  data/app.log     (request log, rotating)
  data/backups/    (backup copies)
  knowledge_base/  (approved source files; archived/ for removed files)
```

## Main files

| File | Job |
| --- | --- |
| `config.py` | Settings from `.env`, admin token |
| `rag_engine.py` | Ingestion, retrieval, prompt, citations, `ask()` |
| `server.py` | Public API, rate limit, logging, request counters |
| `admin_api.py` | Admin and monitoring routes |
| `security.py` | Admin token check |
| `storage.py` | SQLite store: documents, audit, unanswered, usage, backups |
| `ui/chat.html` | Public chat page |
| `ui/admin.html` | Admin dashboard |
| `ui/status.html` | IT monitoring page |
| `ui/debug.html` | Retrieval diagnostics |

## Data flow of one question

1. Guard checks: emergency, greeting, prompt injection, length.
2. FAQ fast path: only when the FAQ question matches closely.
3. Retrieval: up to 4 queries (question, sub-parts, topic expansion,
   previous question for follow-ups). Each query does semantic search
   and BM25 search. Results are merged with Reciprocal Rank Fusion.
4. Dedupe near-identical chunks, keep the best 5.
5. Pack context under the word limit, with
   `[SOURCE: file | section | page | date | url]` headers.
6. Ask the LLM with 17 grounding rules and a 45 s timeout.
7. Keep only citations that point to a retrieved file.
8. If the answer says the information is missing, record the question
   as unanswered and reply with the verified "could not verify" text.

## Target structure

The blueprint suggests a `backend/` + `frontend/` split. The current flat
layout is kept on purpose: it is small, it works, and moving files adds risk
without a benefit for the demonstration. A move is safe later if the team
wants it.
