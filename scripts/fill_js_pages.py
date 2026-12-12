"""Fill JS-rendered org pages (empty text) using the site's own
/backend/api/mega-menu-pages endpoint."""
import json
import urllib.request
import urllib.parse
from pathlib import Path

UA = {"User-Agent": "Mozilla/5.0"}
OUT = Path(__file__).parent / "data_scraped"
API = "https://alkhidmat.org/backend/api/mega-menu-pages?slug="


def api(slug: str):
    url = API + urllib.parse.quote(slug, safe="")
    req = urllib.request.Request(url, headers=UA)
    return json.loads(urllib.request.urlopen(req, timeout=20).read().decode("utf-8", "ignore"))


def flatten(node, depth=0):
    """Turn page+data tree into readable text lines."""
    lines = []
    page = node.get("page") or {}
    data = node.get("data") or []
    if page.get("title"):
        lines.append(page["title"])
    if page.get("description"):
        lines.append(page["description"])
    for child in data:
        if child.get("title"):
            lines.append(child["title"])
        if child.get("description"):
            lines.append(child["description"])
    return "\n".join(l for l in lines if l)


def main():
    path = OUT / "org_pages.json"
    pages = json.loads(path.read_text(encoding="utf-8"))
    for p in pages:
        if len(p.get("text", "").strip()) > 100:
            continue
        try:
            d = api(p["path"])
            if d.get("status") == "true":
                p["text"] = flatten(d)
                p["page_props"] = {"api_page": d.get("page"), "api_children": d.get("data")}
                print(f"filled {p['path']} -> {len(p['text'])} chars")
            else:
                print(f"no api data for {p['path']}")
        except Exception as e:
            print(f"api fail {p['path']}: {e}")
    path.write_text(json.dumps(pages, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
