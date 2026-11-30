#!/usr/bin/env python3
"""Build an optimized WebP photo library for the Iranian Atr website."""
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlencode, quote
from urllib.error import HTTPError
from PIL import Image, ImageOps
from io import BytesIO
import json, re, time, hashlib, html

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "images"
OUT.mkdir(parents=True, exist_ok=True)
API = "https://commons.wikimedia.org/w/api.php"
UA = "IranianAtrImageArchive/1.1 (https://github.com/kazemi44468-bot/iranianatr; contact via repository)"
MAX_SIDE = 1680
WEBP_QUALITY = 82
MAX_OUTPUT_BYTES = 260_000
MAX_NEW_IMAGES = 45
MIN_SOURCE_BYTES = 25_000
SEARCHES = [
    "perfume bottle photography", "luxury perfume bottles",
    "perfume atomizer glass bottle", "perfumer making perfume",
    "perfume laboratory", "essential oil distillation",
    "rose oil distillation", "damask rose harvest",
    "attar perfume traditional", "oud agarwood resin",
    "sandalwood essential oil", "jasmine flowers essential oil",
    "lavender essential oil", "bergamot citrus fruit",
    "vanilla pods spice", "saffron flowers harvest",
    "perfume ingredients natural", "fragrance shop perfume display",
]

def fetch(url, limit=12_000_000, attempts=5):
    for attempt in range(attempts):
        req = Request(url, headers={"User-Agent": UA, "Accept": "image/avif,image/webp,image/*,*/*;q=0.8"})
        try:
            with urlopen(req, timeout=45) as response:
                data = response.read(limit + 1)
                if len(data) > limit:
                    raise ValueError("source exceeds size limit")
                return data
        except HTTPError as exc:
            if exc.code == 429 or 500 <= exc.code < 600:
                delay = min(30, 3 * (attempt + 1))
                print("HTTP", exc.code, "retry in", delay, "seconds", flush=True)
                time.sleep(delay)
                continue
            raise
    raise RuntimeError("retries exhausted")

def api_search(term):
    params = {
        "action": "query", "format": "json", "formatversion": "2",
        "generator": "search", "gsrsearch": "filetype:bitmap " + term,
        "gsrnamespace": "6", "gsrlimit": "18",
        "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata",
        "iiurlwidth": "1680"
    }
    return json.loads(fetch(API + "?" + urlencode(params), 8_000_000).decode("utf-8"))

def optimize_webp(data, target):
    image = Image.open(BytesIO(data))
    if image.mode not in ("RGB", "RGBA"):
        image = image.convert("RGBA" if "transparency" in image.info else "RGB")
    image = ImageOps.exif_transpose(image)
    image.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)
    if image.mode == "RGBA":
        image.save(target, "WEBP", quality=WEBP_QUALITY, method=6)
    else:
        image.convert("RGB").save(target, "WEBP", quality=WEBP_QUALITY, method=6)
    if target.stat().st_size > MAX_OUTPUT_BYTES:
        image.convert("RGB").save(target, "WEBP", quality=76, method=6)
    return image.size, target.stat().st_size

def safe_slug(text):
    text = re.sub(r"\.[^.]+$", "", text)
    text = re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-").lower()
    return (text or "fragrance-photo")[:66]

def clean_meta(value):
    value = html.unescape(re.sub(r"<[^>]+>", "", value or ""))
    return re.sub(r"\s+", " ", value).strip()[:180]

def optimize_existing_seeds():
    for source in list(OUT.iterdir()):
        if source.suffix.lower() not in (".jpg", ".jpeg", ".png"):
            continue
        target = source.with_suffix(".webp")
        try:
            optimize_webp(source.read_bytes(), target)
            source.unlink()
            print("OPTIMIZED", source.name, "->", target.name, target.stat().st_size, flush=True)
        except Exception as exc:
            print("SEED SKIP", source.name, str(exc), flush=True)

def collect_commons():
    seen, manifest, added = set(), [], 0
    for term in SEARCHES:
        if added >= MAX_NEW_IMAGES:
            break
        try:
            result = api_search(term)
            pages = result.get("query", {}).get("pages", [])
            print("SEARCH", term, "results", len(pages), flush=True)
            for page in pages:
                if added >= MAX_NEW_IMAGES:
                    break
                title = page.get("title", "")
                if title in seen:
                    continue
                seen.add(title)
                info = (page.get("imageinfo") or [{}])[0]
                mime = info.get("mime", "")
                width, height = info.get("width", 0), info.get("height", 0)
                source_size = info.get("size", 0)
                if mime not in ("image/jpeg", "image/png", "image/webp"):
                    continue
                if source_size < MIN_SOURCE_BYTES or source_size > 25_000_000:
                    continue
                if min(width, height) < 500 or max(width, height) < 850:
                    continue
                image_url = info.get("thumburl") or info.get("url")
                if not image_url:
                    continue
                digest = hashlib.sha1(title.encode("utf-8")).hexdigest()[:8]
                filename = "commons-" + safe_slug(title.rsplit(":", 1)[-1]) + "-" + digest + ".webp"
                target = OUT / filename
                if target.exists() and target.stat().st_size > 5_000:
                    continue
                try:
                    data = fetch(image_url, 8_000_000)
                    size, output_bytes = optimize_webp(data, target)
                    if output_bytes > 450_000:
                        target.unlink(missing_ok=True)
                        print("SKIP oversized", title, output_bytes, flush=True)
                        continue
                    metadata = info.get("extmetadata", {})
                    artist = clean_meta(metadata.get("Artist", {}).get("value", "Unknown"))
                    license_name = clean_meta(metadata.get("LicenseShortName", {}).get("value", "Check source page"))
                    source_page = "https://commons.wikimedia.org/wiki/" + quote(title.replace(" ", "_"))
                    manifest.append({"file": filename, "title": title, "artist": artist,
                        "license": license_name, "source": source_page,
                        "width": size[0], "height": size[1], "bytes": output_bytes})
                    added += 1
                    print("SAVED", added, filename, size, output_bytes, flush=True)
                    time.sleep(2.0)
                except Exception as exc:
                    print("IMAGE SKIP", title, str(exc)[:220], flush=True)
                    time.sleep(4.0)
            time.sleep(2.0)
        except Exception as exc:
            print("SEARCH SKIP", term, str(exc)[:220], flush=True)
            time.sleep(6.0)
    return manifest

def main():
    optimize_existing_seeds()
    records = collect_commons()
    lines = [
        "# آرشیو تصاویر ایرانیان عطر", "",
        "تصاویر این پوشه برای استفاده وب به WebP تبدیل و بهینه شده‌اند.",
        "حداکثر ضلع تصاویر ۱۶۸۰ پیکسل و کیفیت فشرده‌سازی معمول ۸۲ است.",
        "", "## تصاویر گردآوری‌شده از Wikimedia Commons", "",
        "| فایل | عنوان | پدیدآورنده | مجوز | ابعاد | حجم | منبع |",
        "|---|---|---|---|---:|---:|---|"
    ]
    for item in records:
        lines.append("| {} | {} | {} | {} | {}×{} | {:.0f} KB | [منبع]({}) |".format(
            item["file"], item["title"].replace("|", "/"), item["artist"].replace("|", "/"),
            item["license"].replace("|", "/"), item["width"], item["height"],
            item["bytes"] / 1024, item["source"]))
    images = [p for p in OUT.iterdir() if p.suffix.lower() == ".webp"]
    total_bytes = sum(p.stat().st_size for p in images)
    lines += ["", "## آمار آرشیو", "", f"- تعداد تصاویر WebP: {len(images)}",
              f"- حجم کل: {total_bytes / 1024 / 1024:.2f} MB",
              f"- میانگین حجم: {total_bytes / max(1, len(images)) / 1024:.0f} KB", ""]
    (OUT / "README.md").write_text("\n".join(lines), encoding="utf-8")
    print("FINAL WEBP COUNT:", len(images), "TOTAL MB:", round(total_bytes / 1024 / 1024, 2), flush=True)
    if len(images) < 20:
        raise SystemExit("Too few optimized local images; inspect collection sources.")

if __name__ == "__main__":
    main()
