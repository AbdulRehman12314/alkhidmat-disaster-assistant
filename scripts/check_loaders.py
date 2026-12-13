"""Check the document loaders with real sample files.

The live knowledge base holds only TXT and CSV files, so the PDF, JSON and
HTML loaders never run in normal use. This script writes one small sample file
of each type to a temporary folder, points the indexer at that folder and runs
the real loader dispatch in rag_engine. It does not touch knowledge_base/ and
does not need an API key.

Run: python scripts/check_loaders.py
"""
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import rag_engine as rag


def _build_pdf(path: Path, lines):
    """Write a small one-page PDF with a Helvetica text layer (no extra package)."""
    ops = ["BT", "/F1 12 Tf", "72 720 Td", "14 TL"]
    for line in lines:
        safe = line.replace("\\", r"\\").replace("(", r"\(").replace(")", r"\)")
        ops.append(f"({safe}) Tj T*")
    ops.append("ET")
    stream = "\n".join(ops).encode("latin-1")

    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
    ]

    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref_at = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode()
    out += b"0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += (f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref_at}\n%%EOF\n").encode()
    path.write_bytes(bytes(out))


def _write_samples(folder: Path):
    (folder / "sample.txt").write_text(
        "Shelter\nA shelter tent costs PKR 25000.\nSource: https://alkhidmat.org\n",
        encoding="utf-8")
    (folder / "sample.md").write_text(
        "# Ration\nOne ration package feeds a family for one month.\n", encoding="utf-8")
    (folder / "sample.csv").write_text(
        "question,answer,keywords\n"
        "What is a ration package?,Food for one month,ration food\n"
        "How do I volunteer?,Apply on the website,volunteer\n", encoding="utf-8")
    (folder / "sample.json").write_text(json.dumps({
        "title": "Ration package",
        "text": "A ration package feeds a family for one month.",
        "url": "https://alkhidmat.org/example",
    }), encoding="utf-8")
    (folder / "sample.html").write_text(
        "<html><head><style>p{color:red}</style><script>var x = 1;</script></head>"
        "<body><nav>Home</nav><h1>Medical camp</h1>"
        "<p>A medical camp gives free check-ups.</p></body></html>", encoding="utf-8")
    _build_pdf(folder / "sample.pdf", ["Disaster response",
                                       "Alkhidmat runs medical camps after floods."])


def main():
    original = rag.KNOWLEDGE_DIR
    failed = 0
    rows = []
    try:
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            _write_samples(folder)
            rag.KNOWLEDGE_DIR = folder
            records = rag._read_documents()
    finally:
        rag.KNOWLEDGE_DIR = original

    by_file = {}
    for record in records:
        by_file.setdefault(record["meta"]["source_file"], []).append(record)

    for name in ("sample.txt", "sample.md", "sample.csv", "sample.json",
                 "sample.html", "sample.pdf"):
        items = by_file.get(name, [])
        chars = sum(len(item["text"]) for item in items)
        if not items:
            rows.append((name, False, "no records"))
        elif name == "sample.html":
            body = items[0]["text"]
            clean = not any(token in body for token in ("<p>", "var x", "color:red", "Home"))
            rows.append((name, clean and "check-ups" in body,
                         f"{len(items)} record, {chars} chars without script/style/nav"))
        elif name == "sample.pdf":
            page = items[0]["meta"].get("page_number")
            ok = page == 1 and "medical camps" in items[0]["text"]
            rows.append((name, ok, f"{len(items)} page, {chars} chars, page_number={page}"))
        elif name == "sample.csv":
            rows.append((name, len(items) == 2, f"{len(items)} rows, {chars} chars"))
        else:
            rows.append((name, chars > 20, f"{len(items)} record, {chars} chars"))

    print(f"{'file':12s} result  detail")
    for name, ok, detail in rows:
        print(f"{name:12s} {'PASS' if ok else 'FAIL'}    {detail}")
        failed += 0 if ok else 1
    print(f"\n{len(rows) - failed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
