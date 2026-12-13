# User manual

## Public chat

Open the site address in any browser. On a phone it works the same way.

- Type a question in the box and press **Send**.
- English, Urdu script and Roman Urdu are supported.
- The answer shows the source files under it.
- To continue a topic, ask a short follow-up such as "and the price?"
- Use the quick buttons on the welcome screen for common questions.
- For an emergency, press the orange **Emergency** button. It shows the
  verified helpline numbers.

The assistant only answers from approved Alkhidmat documents. If it cannot
find a verified answer, it says so and gives the contact details. It does not
guess.

## Admin dashboard (`/admin`)

Sign in with the admin token. Ask IT for it.

**Add or update a document**

1. Choose a PDF, TXT, CSV, JSON, HTML or MD file (up to 10 MB).
2. Press **Upload and index**. The index rebuilds automatically.
3. Check the status column. It must show **indexed**.
4. Ask a test question in the chat page.

If the page says the file has no readable text, the chat cannot use it. This
happens with a scanned PDF that has no text layer. Save the PDF with a text
layer, or upload a TXT or CSV version. The status column then shows **no_text**.

Uploading a file with the same name replaces it and raises its version.

**Archive a document**

Press **Archive**. The file moves to `knowledge_base/archived/` and leaves the
index. Restore it by moving it back and pressing **Rebuild index**.

**Unanswered questions**

These are questions where no verified evidence was found. Read them. Add an
approved document about the topic. Then press **Resolved**.

**Audit log**

Shows who did what and when: logins, uploads, archives, rebuilds, backups.

**Backup**

Press **Create backup now**. It copies the index, the admin database and the
knowledge base to `data/backups/<timestamp>/`.

## IT status page (`/status`)

Open `/status`. It refreshes every 10 seconds and shows:

- server up or degraded
- uptime, index size, document count
- requests today, average answer time, slow and failed requests
- LLM provider keys configured
- database sizes and the last backup

A red dot means the index is missing or empty, or the server is not reachable.
