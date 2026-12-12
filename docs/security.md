# Security notes

## Controls in place

| Control | How it works |
| --- | --- |
| Admin authentication | Shared token in the `X-Admin-Token` header. Checked with constant-time compare |
| Token storage | Server side only. The browser keeps it in `sessionStorage` and clears it on logout |
| Rate limiting | 60 chat requests per IP per hour (configurable) |
| Input validation | Empty or over-2000-character messages are rejected. Uploads allow only TXT, PDF, CSV, JSON, HTML, MD up to 10 MB |
| Audit log | Login, upload, archive, reindex, backup and failures are written to `data/app.db` |
| Prompt-injection guard | Known injection phrases are blocked before retrieval |
| Citation filter | The answer can only cite files that were retrieved |
| Timeouts | LLM calls stop after 45 s instead of hanging |
| Secret handling | Keys live in `.env`, which is not committed and not copied into the image |
| Logging | Rotating log in `data/app.log`; no API keys are written |

## Before go-live (planned, not built)

1. **Real user accounts.** One shared token is fine for a demo or a small
   internal pilot. For wider use, add staff accounts, roles (viewer, editor,
   admin) and password hashing or Alkhidmat SSO.
2. **HTTPS.** Required. See `docs/deployment.md`.
3. **Data retention.** Decide how long chat questions, unanswered questions
   and audit rows stay. Add a cleanup job.
4. **Backups.** Run the backup button on a schedule and test a restore.
5. **Provider data policy.** Confirm that the chosen AI provider may receive
   public Alkhidmat content only. Do not send donor or beneficiary data.
6. **Review queue.** Unanswered questions are stored. Check them weekly and
   add approved documents.

## Known limits

- Rate limiting is in memory. A restart clears it. For several servers, use
  Redis or the Nginx `limit_req` module.
- The audit log is append-only in SQLite, but a database admin can edit it.
- There is no CSRF protection because the admin API uses a header token, not
  cookies.
- Uploaded files are stored as sent. Only text is indexed; a PDF with no text
  layer adds nothing.
