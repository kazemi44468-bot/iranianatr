#!/usr/bin/env python3
"""Collect and optimize a curated fragrance photo library as WebP."""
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
UA = "IranianAtrImageArchive/1.2 (https://github.com/kazemi44468-bot/iranianatr)"
MAX_SIDE = 1680
WEBP_QUALITY = 82
MAX_OUTPUT_BYTES = 320_000
MAX_NEW_IMAGES = 35
MIN_SOURCE_BYTES = 25_000
CATEGORIES = [
    "Category:Perfumes", "Category:Groups of scent bottles",
    "Category:Essential oils", "Category:Perfume ingredients",
    "Category:Perfume shops", "Category:Rose oil",
    "Category:Rose oil distillation", "Category:Perfume bottles",
    "Category:Perfume manufacture", "Category:Lavender",
]
INCLUDE = ("perfume", "perfumer", "fragrance", "attar", "essential oil", "rose",
           "jasmine", "lavender", "oud", "agarwood", "sandalwood", "distillation",
           "scent", "bottle", "aroma", "aromatic", "incense", "bergamot", "vanilla",
           "saffron", "oil", "flacon", "parfum", "cologne", "eau de")
EXCLUDE = ("logo", "diagram", "chemical structure", "map", "cigar", "cognac",
           "headquarter", "insect destroyer", "tanglefoot", "soap duck", "chart")

def fetch(url, limit=12_000_000, attempts=3):
    for attempt in range(attempts):
        req = Request(url, headers={"User-Agent": UA, "Accept": "image/webp,image/*,*/*;q=0.8"})
        try:
            with urlopen(req, timeout=30) as response:
                data = response.read(limit + 1)
                if len(data) > limit:
                    raise ValueError("source exceeds size limit")
                return data
        except HTTPError as exc:
            if exc.code == 429 or 500 <= exc.code < 600:
                delay = min(12, 2 * (attempt + 1))
                print("HTTP", exc.code, "retry in", delay, "seconds", flush=True)
                time.sleep(delay)
                continue
            raise
    raise RuntimeError("retries exhausted")

def api_category(category):
    params = {"action":"query", "format":"json", "formatversion":"2",
        "generator":"categorymembers", "gcmtitle":category, "gcmtype":"file",
        "gcmlimit":"50", "prop":"imageinfo", "iiprop":"url|size|mime|extmetadata",
        "iiurlwidth":str(MAX_SIDE)}
    return json.loads(fetch(API + "?" + urlencode(params), 8_000_000).decode("utf-8"))

def optimize_webp(data, target):
    image = ImageOps.exif_transpose(Image.open(BytesIO(data)))
    if image.mode not in ("RGB", "RGBA"):
        image = image.convert("RGBA" if "transparency" in image.info else "RGB")
    image.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)
    image.save(target, "WEBP", quality=WEBP_QUALITY, method=6)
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

def optimize_existing_sources():
    for source in list(OUT.iterdir()):
        if source.suffix.lower() not in (".jpg", ".jpeg", ".png"):
            continue
        target = source.with_suffix(".webp")
        try:
            optimize_webp(source.read_bytes(), target)
            source.unlink()
            print("OPTIMIZED", source.name, "->", target.name, target.stat().st_size, flush=True)
        except Exception as exc:
            print("SOURCE SKIP", source.name, str(exc), flush=True)

def existing_manifest():
    result = {}
    readme = OUT / "README.md"
    if not readme.exists():
        return result
    for line in readme.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|"):
            continue
        cells = [x.strip() for x in line.split("|")[1:-1]]
        if len(cells) < 6 or "commons-" not in cells[0]:
            continue
        filename = cells[0].replace(chr(96), "")
        source_match = re.search(r"\((https?://[^)]+)\)", cells[5])
        result[filename] = {"file":filename, "title":cells[1], "artist":cells[2],
            "license":cells[3], "source":source_match.group(1) if source_match else ""}
    return result

def collect_commons():
    seen, records, added = set(), [], 0
    for category in CATEGORIES:
        if added >= MAX_NEW_IMAGES:
            break
        try:
            pages = api_category(category).get("query", {}).get("pages", [])
            print("CATEGORY", category, "results", len(pages), flush=True)
            for page in pages:
                if added >= MAX_NEW_IMAGES:
                    break
                title = page.get("title", "")
                if title in seen:
                    continue
                seen.add(title)
                low = title.lower()
                if not any(word in low for word in INCLUDE) or any(word in low for word in EXCLUDE):
                    continue
                info = (page.get("imageinfo") or [{}])[0]
                mime, width, height, source_size = (info.get("mime",""), info.get("width",0),
                    info.get("height",0), info.get("size",0))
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
                stem = "commons-" + safe_slug(title.rsplit(":",1)[-1])
                filename = stem + "-" + digest + ".webp"
                target = OUT / filename
                legacy_target = OUT / (stem + "-" + digest[:7] + ".webp")
                if (target.exists() and target.stat().st_size > 5_000) or legacy_target.exists():
                    continue
                try:
                    data = fetch(image_url, 8_000_000)
                    size, output_bytes = optimize_webp(data, target)
                    if output_bytes > 500_000:
                        target.unlink(missing_ok=True)
                        print("SKIP oversized", title, output_bytes, flush=True)
                        continue
                    meta = info.get("extmetadata", {})
                    artist = clean_meta(meta.get("Artist",{}).get("value","Unknown"))
                    license_name = clean_meta(meta.get("LicenseShortName",{}).get("value","Check source page"))
                    source_page = "https://commons.wikimedia.org/wiki/" + quote(title.replace(" ","_"))
                    records.append({"file":filename,"title":title,"artist":artist,
                        "license":license_name,"source":source_page,"width":size[0],
                        "height":size[1],"bytes":output_bytes})
                    added += 1
                    print("SAVED", added, filename, size, output_bytes, flush=True)
                    time.sleep(1.2)
                except Exception as exc:
                    print("IMAGE SKIP", title, str(exc)[:180], flush=True)
                    time.sleep(2.0)
            time.sleep(1.2)
        except Exception as exc:
            print("CATEGORY SKIP", category, str(exc)[:180], flush=True)
            time.sleep(2.0)
    return records

def main():
    optimize_existing_sources()
    previous = existing_manifest()
    new_records = collect_commons()
    for item in new_records:
        previous[item["file"]] = item
    (OUT / "sources-batch-latest.json").write_text(
        json.dumps(new_records, ensure_ascii=False, indent=2), encoding="utf-8")
    image_files = [p for p in OUT.iterdir() if p.suffix.lower() == ".webp"]
    total_bytes = sum(p.stat().st_size for p in image_files)
    lines = ["# آرشیو تصاویر ایرانیان عطر", "",
        "تصاویر این پوشه به‌صورت محلی ذخیره شده و برای استفاده در وب به WebP بهینه شده‌اند.",
        "", "## مشخصات فنی", "", "- فرمت: WebP",
        f"- حداکثر ضلع: {MAX_SIDE} پیکسل", f"- کیفیت فشرده‌سازی: {WEBP_QUALITY} (برای فایل‌های سنگین ۷۶)",
        f"- تعداد تصاویر: {len(image_files)}", f"- حجم کل: {total_bytes / 1024 / 1024:.2f} مگابایت",
        f"- میانگین حجم: {total_bytes / max(1,len(image_files)) / 1024:.0f} کیلوبایت",
        "", "## تصاویر Wikimedia Commons و اطلاعات انتساب", "",
        "| فایل | عنوان | پدیدآورنده | مجوز | حجم | منبع |", "|---|---|---|---|---:|---|"]
    for filename, item in sorted(previous.items()):
        path = OUT / filename
        if not path.exists():
            continue
        lines.append("| {} | {} | {} | {} | {:.0f} KB | [صفحه منبع]({}) |".format(
            filename, item.get("title","").replace("|","/"),
            item.get("artist","نامشخص").replace("|","/"),
            item.get("license","بررسی صفحه منبع").replace("|","/"),
            path.stat().st_size/1024, item.get("source","")))
    seeds = [p for p in image_files if not p.name.startswith("commons-")]
    lines += ["", "## تصاویر اولیه", ""]
    lines += ["- {} — {:.0f} KB".format(p.name,p.stat().st_size/1024) for p in seeds]
    lines.append("")
    (OUT / "README.md").write_text("\n".join(lines), encoding="utf-8")
    print("FINAL WEBP COUNT:",len(image_files),"TOTAL MB:",round(total_bytes/1024/1024,2),flush=True)
    if len(image_files) < 70:
        raise SystemExit("The archive is below the 70-image target.")

if __name__ == "__main__":
    main()
