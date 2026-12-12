"""Download Alkhidmat logos and disaster-management images into static/."""
import json
import re
import urllib.request
from pathlib import Path

from bs4 import BeautifulSoup

OUT_IMAGES = Path(__file__).parent.parent / "static" / "images"
OUT_LOGOS = Path(__file__).parent.parent / "static" / "logos"
OUT_IMAGES.mkdir(parents=True, exist_ok=True)
OUT_LOGOS.mkdir(parents=True, exist_ok=True)
SCRAPED = Path(__file__).parent / "data_scraped"

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"}


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers=UA)
    return urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")


def download(url: str, dest: Path) -> bool:
    try:
        req = urllib.request.Request(url, headers=UA)
        data = urllib.request.urlopen(req, timeout=30).read()
        if len(data) < 500:  # skip tracking pixels / broken files
            return False
        dest.write_bytes(data)
        return True
    except Exception as e:
        print(f"  failed {url}: {e}")
        return False


def safe_name(url: str, prefix: str = "img") -> str:
    tail = url.split("?")[0].rstrip("/").rsplit("/", 1)[-1]
    tail = re.sub(r"[^\w.\-]+", "_", tail)[:60]
    if "." not in tail:
        tail += ".jpg"
    return f"{prefix}_{tail}"


def scrape_logos():
    """Grab the Alkhidmat logo from both sites."""
    found = {}
    for name, url in [("org", "https://alkhidmat.org/"), ("com", "https://alkhidmat.com/")]:
        try:
            soup = BeautifulSoup(fetch(url), "lxml")
            for img in soup.find_all("img"):
                src = img.get("src") or img.get("data-src") or ""
                alt = (img.get("alt") or "").lower()
                if src.startswith("//"):
                    src = "https:" + src
                elif src.startswith("/"):
                    src = ("https://alkhidmat.org" if name == "org" else "https://alkhidmat.com") + src
                blob = (src + " " + alt).lower()
                if "logo" in blob or "alkhidmat" in blob:
                    dest = OUT_LOGOS / f"alkhidmat_{name}_logo.png"
                    if download(src, dest):
                        found[name] = f"/static/logos/{dest.name}"
                        print(f"logo {name}: {src} -> {dest.name}")
                    break
        except Exception as e:
            print(f"logo {name} failed: {e}")
    return found


def scrape_dm_images():
    """Download images from the scraped DM page records (success stories,
    service icons, banners)."""
    saved = []
    pages = json.loads((SCRAPED / "org_pages.json").read_text(encoding="utf-8")) + \
            json.loads((SCRAPED / "com_pages.json").read_text(encoding="utf-8"))
    seen = set()
    for p in pages:
        for url in p.get("images", []):
            if url in seen:
                continue
            seen.add(url)
            # skip tiny icons/svg placeholders and unrelated site chrome
            low = url.lower()
            if low.endswith(".svg") or "logo" in low or "icon" in low:
                continue
            dest = OUT_IMAGES / safe_name(url)
            if dest.exists():
                continue
            if download(url, dest):
                saved.append(f"/static/images/{dest.name}")
                print(f"img: {url} -> {dest.name}")
    return saved


if __name__ == "__main__":
    print("== logos ==")
    logos = scrape_logos()
    print(logos)
    print("== images ==")
    imgs = scrape_dm_images()
    print(f"saved {len(imgs)} images")
