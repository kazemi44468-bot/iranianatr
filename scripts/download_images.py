#!/usr/bin/env python3
"""Collect a curated, locally stored fragrance photo library."""
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import quote, urlencode
import json, re, time, hashlib

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "images"
OUT.mkdir(parents=True, exist_ok=True)
API = "https://commons.wikimedia.org/w/api.php"
UA = "IranianAtrImageArchive/1.0 (GitHub Actions; image collection)"
SEEDS = [
("perfume-luxury-01.png","https://cdn.shopify.com/s/files/1/0867/4204/0925/files/scene_4316e136-bc18-48e3-b4cd-b6378147bfc8.png?quality=75&v=1775225586&width=3840"),
("perfume-workshop-01.png","https://orientaldream.b-cdn.net/img/blog/102.png"),
("iranian-damask-rose-01.png","https://img2.tradewheel.com/uploads/images/products/3/5/0462365001756228076-premium-iranian-dama.png"),
("perfume-studio-01.png","https://static.wixstatic.com/media/02c094_72dcab8940204490bf735d24c1101ae4~mv2.png/v1/fit/w_500%2Ch_500%2Cq_90/file.png"),
("fragrance-ingredients-01.png","https://shuoorperfumes.com/cdn/shop/articles/luxury_perfume_ingredients_392728d0-6ace-4992-aad7-2a94969efe75.png?v=1782893227&width=1536"),
("attar-distillation-01.png","https://cdn.shopify.com/s/files/1/0273/7727/files/attar-distillation.png?v=1781130184"),
("attar-display-01.webp","https://eravattrading.in/cdn/shop/articles/The_History_of_Attars_in_Indian_and_Middle_Eastern_Culture.webp?v=1754639054&width=1536"),
]
CATEGORIES = ["Category:Perfumes","Category:Groups of scent bottles","Category:Essential oils","Category:Perfume ingredients","Category:Perfume shops","Category:Rose oil","Category:Rose oil distillation"]
MAX_NEW = 45
MAX_BYTES = 3_000_000
MIN_BYTES = 65_000
SKIP = ("logo","diagram","chemical structure","synthesis","map","chart","drawing","poster","advertisement")

def get_bytes(url, limit=MAX_BYTES):
    req = Request(url, headers={"User-Agent": UA})
    with urlopen(req, timeout=40) as response:
        return response.read(limit + 1)

def valid(data):
    return len(data) > MIN_BYTES and data.startswith((b"\\xff\\xd8\\xff", b"\\x89PNG\\r\\n\\x1a\\n", b"RIFF"))

def api(params):
    return json.loads(get_bytes(API + "?" + urlencode(params), 12_000_000).decode("utf-8"))

def slug(title):
    stem = title.rsplit(":", 1)[-1]
    stem = re.sub(r"\\.(jpe?g|png|webp)$", "", stem, flags=re.I)
    return (re.sub(r"[^A-Za-z0-9]+", "-", stem).strip("-").lower() or "fragrance-photo")[:65]

def seed():
    for filename, url in SEEDS:
        target = OUT / filename
        if target.exists() and target.stat().st_size > MIN_BYTES:
            continue
        try:
            data = get_bytes(url)
            if not valid(data):
                raise ValueError("invalid image or over size limit")
            target.write_bytes(data)
            print("OK seed", filename, len(data))
        except Exception as exc:
            print("SKIP seed", filename, exc)

def collect():
    seen, records, added = set(), [], 0
    for category in CATEGORIES:
        if added >= MAX_NEW:
            break
        try:
            result = api({"action":"query","format":"json","formatversion":"2",
                "generator":"categorymembers","gcmtitle":category,"gcmtype":"file","gcmlimit":"50",
                "prop":"imageinfo","iiprop":"url|size|mime|extmetadata","iiurlwidth":"1800"})
            for page in result.get("query", {}).get("pages", []):
                if added >= MAX_NEW:
                    break
                title = page.get("title", "")
                if title in seen:
                    continue
                seen.add(title)
                if any(word in title.lower() for word in SKIP):
                    continue
                info = (page.get("imageinfo") or [{}])[0]
                mime, w, h, size = info.get("mime",""), info.get("width",0), info.get("height",0), info.get("size",0)
                if mime not in ("image/jpeg","image/png","image/webp") or size < MIN_BYTES or size > 15_000_000:
                    continue
                if not ((w >= 900 and h >= 600) or (w >= 600 and h >= 900)):
                    continue
                image_url = info.get("thumburl") or info.get("url")
                if not image_url:
                    continue
                ext = ".jpg" if mime == "image/jpeg" else (".png" if mime == "image/png" else ".webp")
                filename = "commons-" + slug(title) + "-" + hashlib.sha1(title.encode()).hexdigest()[:7] + ext
                target = OUT / filename
                if target.exists() and target.stat().st_size > MIN_BYTES:
                    continue
                try:
                    data = get_bytes(image_url)
                    if len(data) > MAX_BYTES or not valid(data):
                        continue
                    target.write_bytes(data)
                    meta = info.get("extmetadata", {})
                    artist = re.sub("<[^>]+>", "", meta.get("Artist",{}).get("value","Unknown"))[:160]
                    license_name = re.sub("<[^>]+>", "", meta.get("LicenseShortName",{}).get("value","See source page"))
                    page_url = "https://commons.wikimedia.org/wiki/" + quote(title.replace(" ","_"))
                    records.append((filename,title,artist,license_name,page_url))
                    added += 1
                    print("OK Commons", added, filename, len(data))
                    time.sleep(0.15)
                except Exception as exc:
                    print("SKIP Commons", title, exc)
        except Exception as exc:
            print("SKIP category", category, exc)
    return records

def main():
    seed()
    records = collect()
    lines = ["# آرشیو تصاویر عطر، ادکلن و اسانس","","تصاویر این پوشه به‌صورت محلی ذخیره شده‌اند.","",
      "## تصاویر Wikimedia Commons","","| فایل | عنوان | پدیدآورنده | مجوز | منبع |","|---|---|---|---|---|"]
    for filename,title,artist,lic,url in records:
        lines.append("| {} | {} | {} | {} | [مشاهده]({}) |".format(filename,title.replace("|","/"),artist.replace("|","/"),lic.replace("|","/"),url))
    lines += ["","فایل‌های اولیه با پیشوندهای perfume، attar و fragrance نیز نگهداری می‌شوند.",""]
    (OUT / "README.md").write_text("\\n".join(lines), encoding="utf-8")
    total = sum(p.suffix.lower() in (".jpg",".jpeg",".png",".webp") for p in OUT.iterdir())
    print("TOTAL LOCAL IMAGE FILES:", total)
    if total < 20:
        raise SystemExit("Collection remains below 20 images; inspect sources.")

if __name__ == "__main__":
    main()
