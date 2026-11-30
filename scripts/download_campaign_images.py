#!/usr/bin/env python3
"""Add a curated set of portrait, fashion and lifestyle campaign photographs."""
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlencode, quote
from io import BytesIO
from PIL import Image, ImageOps
import hashlib, html, json, re, time

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "images"
OUT.mkdir(parents=True, exist_ok=True)
API = "https://commons.wikimedia.org/w/api.php"
UA = "IranianAtrCampaignImageCollector/1.0 (https://github.com/kazemi44468-bot/iranianatr)"
QUERIES = [
    "woman fashion portrait editorial photography",
    "woman perfume fashion advertising portrait",
    "Iranian woman portrait photography",
    "Middle Eastern woman fashion portrait",
    "man fashion portrait editorial photography",
    "male model formal fashion portrait",
    "men luxury fashion campaign portrait",
    "couple fashion editorial photography",
    "couple lifestyle fashion portrait",
    "urban street fashion portrait",
    "street style fashion photography",
    "young adult fashion portrait",
    "perfume advertising campaign model",
    "fragrance fashion campaign photography",
]
EXCLUDE = ("painting", "drawing", "statue", "sculpture", "logo", "poster", "advertisement scan",
           "film still", "screenshot", "album cover", "politician", "military", "police")
def fetch(url, limit=10_000_000):
    req = Request(url, headers={"User-Agent": UA})
    with urlopen(req, timeout=35) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise ValueError("file too large")
    return data
def slug(s):
    s = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
    return s[:55] or "campaign-photo"
def clean(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s or ""))).strip()[:160]
def main():
    existing = {p.stem for p in OUT.glob("*.webp")}
    chosen, manifest = set(), []
    for query in QUERIES:
        if len(manifest) >= 30:
            break
        params = {"action":"query","format":"json","formatversion":"2",
                  "generator":"search","gsrsearch":query,"gsrnamespace":"6","gsrlimit":"30",
                  "prop":"imageinfo","iiprop":"url|size|mime|extmetadata","iiurlwidth":"1500"}
        try:
            payload = json.loads(fetch(API+"?"+urlencode(params), 6_000_000).decode("utf-8"))
            pages = payload.get("query",{}).get("pages",[])
        except Exception as e:
            print("SEARCH_SKIP", query, str(e)[:120], flush=True); continue
        for page in pages:
            if len(manifest) >= 30: break
            title = page.get("title","")
            low = title.lower()
            if title in chosen or any(x in low for x in EXCLUDE): continue
            info = (page.get("imageinfo") or [{}])[0]
            if info.get("mime") not in ("image/jpeg","image/png","image/webp"): continue
            if min(info.get("width",0),info.get("height",0)) < 600: continue
            if info.get("size",0) < 30000 or info.get("size",0) > 25000000: continue
            meta = info.get("extmetadata",{})
            license_name = clean(meta.get("LicenseShortName",{}).get("value",""))
            if not license_name: continue
            artist = clean(meta.get("Artist",{}).get("value","Unknown"))
            url = info.get("thumburl") or info.get("url")
            if not url: continue
            digest = hashlib.sha1(title.encode()).hexdigest()[:8]
            name = "campaign-" + slug(title.rsplit(":",1)[-1]) + "-" + digest + ".webp"
            if name[:-5] in existing or (OUT/name).exists(): continue
            try:
                raw = fetch(url)
                im = ImageOps.exif_transpose(Image.open(BytesIO(raw))).convert("RGB")
                im.thumbnail((1680,1680),Image.Resampling.LANCZOS)
                target = OUT/name
                im.save(target,"WEBP",quality=82,method=6)
                if target.stat().st_size > 450000:
                    im.save(target,"WEBP",quality=76,method=6)
                if target.stat().st_size > 550000:
                    target.unlink(); continue
                chosen.add(title); existing.add(name[:-5])
                source = "https://commons.wikimedia.org/wiki/" + quote(title.replace(" ","_"))
                manifest.append({"file":name,"title":title,"creator":artist,"license":license_name,
                                 "source":source,"bytes":target.stat().st_size})
                print("ADDED",len(manifest),name,flush=True)
                time.sleep(.5)
            except Exception as e:
                print("IMAGE_SKIP",title,str(e)[:100],flush=True)
        time.sleep(.8)
    (OUT/"campaign-images-manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding="utf-8")
    print("CAMPAIGN_IMAGES_ADDED",len(manifest),flush=True)
    if len(manifest) < 20:
        raise SystemExit("Fewer than 20 suitable images found; refusing incomplete batch.")
if __name__ == "__main__":
    main()

# Trigger curated campaign photo collection after workflow installation.
