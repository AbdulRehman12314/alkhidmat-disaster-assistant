"""Scrape Alkhidmat disaster-management content from alkhidmat.org and
alkhidmat.com into structured data for the knowledge base.

Outputs (scripts/data_scraped/):
  - org_pages.json          full text of alkhidmat.org pages
  - com_pages.json          full text of alkhidmat.com pages
  - com_faqs.json           FAQ Q&A extracted from Next.js RSC payload
  - disaster_services.json  donation-for services on the org DM page
"""
import json
import re
import time
import urllib.request
from pathlib import Path

from bs4 import BeautifulSoup

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"}
OUT = Path(__file__).parent / "data_scraped"
OUT.mkdir(exist_ok=True)

ORG = "https://alkhidmat.org"
COM = "https://alkhidmat.com"

ORG_PAGES = [
    "/donations/area-of-work/disaster-management",
    "/donations/area-of-work",
    "/donations/ways-of-giving",
    "/about-us/latest/faqs",
    "/about-us/get-in-touch/contact-us",
    "/about-us/get-in-touch/regions",
    "/about-us/introduction",
    "/get-involved/become-a-volunteer",
    "/get-involved/become-a-volunteer/volunteer",
    "/get-involved/become-a-volunteer/digital-volunteer",
    "/get-involved/volunteer",
    "/about-us/latest/blog/alkhidmat-boosts-disaster-preparedness-through-cutting-edge-training-and-equipment-a-major-milestone-achieved",
    "/about-us/latest/blog/alkhidmat-foundation-spends-rs110-billion-on-flood-relief-and-rehabilitation-across-pakistan",
]

COM_PAGES = [
    "/programs",
    "/programs/disaster-management",
    "/programs/community-service",
    "/programs/volunteer-management",
    "/programs/water-supply-sources",
    "/programs/islamic-microfinance",
    "/programs/orphan-care",
    "/programs/bano-qabil",
    "/programs/skill-development-centers",
    "/about-us",
    "/get-involved",
    "/donation-appeal",
]


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers=UA)
    return urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")


def clean(text: str) -> str:
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def page_record(base: str, path: str) -> dict:
    url = base + path
    html = fetch(url)
    soup = BeautifulSoup(html, "lxml")
    main = soup.find("main") or soup.body
    text = clean(main.get_text("\n"))
    desc = ""
    md = soup.find("meta", attrs={"name": "description"}) or soup.find("meta", attrs={"property": "og:description"})
    if md and md.get("content"):
        desc = md["content"]
    title = ""
    t = soup.find("title")
    if t:
        title = t.get_text(strip=True)
    # collect image urls on the page for later download
    imgs = []
    for img in main.find_all("img"):
        src = img.get("src") or img.get("data-src") or ""
        if src.startswith("//"):
            src = "https:" + src
        elif src.startswith("/"):
            src = base + src
        if src and src.startswith("http"):
            imgs.append(src)
    # Next.js __NEXT_DATA__ pageProps (recovers JS-rendered pages)
    props = None
    m = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>',
                  html, re.S)
    if m:
        try:
            nd = json.loads(m.group(1))
            props = nd.get("props", {}).get("pageProps")
        except Exception:
            pass
    return {"url": url, "path": path, "title": title,
            "meta_description": desc, "text": text, "images": imgs[:40],
            "page_props": props}


def extract_com_faqs(html: str):
    """Pull FAQ Q&A pairs out of the Next.js RSC payload."""
    faqs = []
    pushes = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)', html, re.S)
    blob = "".join(pushes)
    # unescape \" sequences
    blob = blob.replace('\\"', '"').replace("\\n", "\n")
    for m in re.finditer(r'\{"question":"(.*?)","answer":"(.*?)"\}', blob):
        faqs.append({"question": m.group(1), "answer": m.group(2)})
    return faqs


def extract_org_services(html: str):
    """Donation-for services on the org DM page: <label>Name <strong>PKR x</strong></label>,
    plus headline stats in .package-title <strong>num</strong><span>Label</span>."""
    soup = BeautifulSoup(html, "lxml")
    services = []
    for label in soup.select(".our-services label"):
        strong = label.find("strong")
        name = label.get_text(" ", strip=True)
        price = ""
        if strong:
            price = re.sub(r"[^\d,]", "", strong.get_text())
            name = name.replace(strong.get_text(), "").strip()
        if name and name not in [s["name"] for s in services]:
            services.append({"name": name, "price_pkr": price})
    stats = []
    for pt in soup.select(".package-title"):
        strong = pt.find("strong")
        span = pt.find("span")
        if strong and span:
            stats.append({"value": strong.get_text(strip=True),
                          "label": span.get_text(strip=True)})
    return {"services": services, "stats": stats}


def scrape_org():
    pages = []
    html_dm = None
    for i, path in enumerate(ORG_PAGES, 1):
        url = ORG + path
        try:
            rec = page_record(ORG, path)
            pages.append(rec)
            if path == "/donations/area-of-work/disaster-management":
                html_dm = fetch(url)
            print(f"[org {i}/{len(ORG_PAGES)}] {path} ({len(rec['text'])} chars)")
        except Exception as e:
            print(f"[org FAIL] {path}: {e}")
        time.sleep(0.35)
    (OUT / "org_pages.json").write_text(
        json.dumps(pages, ensure_ascii=False, indent=2), encoding="utf-8")
    dm = extract_org_services(html_dm) if html_dm else {"services": [], "stats": []}
    (OUT / "disaster_services.json").write_text(
        json.dumps(dm, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"org pages: {len(pages)}, services: {dm['services']}, stats: {len(dm['stats'])}")


def scrape_com():
    pages = []
    faqs = []
    for i, path in enumerate(COM_PAGES, 1):
        url = COM + path
        try:
            html = fetch(url)
            rec = page_record(COM, path)
            pages.append(rec)
            if "/disaster-management" in path:
                faqs = extract_com_faqs(html)
            print(f"[com {i}/{len(COM_PAGES)}] {path} ({len(rec['text'])} chars)")
        except Exception as e:
            print(f"[com FAIL] {path}: {e}")
        time.sleep(0.35)
    (OUT / "com_pages.json").write_text(
        json.dumps(pages, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "com_faqs.json").write_text(
        json.dumps(faqs, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"com pages: {len(pages)}, faqs: {len(faqs)}")


if __name__ == "__main__":
    scrape_org()
    scrape_com()
