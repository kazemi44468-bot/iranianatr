#!/usr/bin/env python3
"""Download the curated fragrance image collection into assets/images/."""
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlparse
import time

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "images"
OUT.mkdir(parents=True, exist_ok=True)

IMAGES = [
    ("perfume-luxury-01.png", "https://cdn.shopify.com/s/files/1/0867/4204/0925/files/scene_4316e136-bc18-48e3-b4cd-b6378147bfc8.png?quality=75&v=1775225586&width=3840", "luxury bottle, roses and amber"),
    ("perfume-workshop-01.png", "https://orientaldream.b-cdn.net/img/blog/102.png", "artisan perfume workshop and copper still"),
    ("iranian-damask-rose-01.png", "https://img2.tradewheel.com/uploads/images/products/3/5/0462365001756228076-premium-iranian-dama.png", "Iranian damask rose presentation"),
    ("perfume-studio-01.png", "https://static.wixstatic.com/media/02c094_72dcab8940204490bf735d24c1101ae4~mv2.png/v1/fit/w_500%2Ch_500%2Cq_90/file.png", "perfume studio and glass bottles"),
    ("fragrance-ingredients-01.png", "https://shuoorperfumes.com/cdn/shop/articles/luxury_perfume_ingredients_392728d0-6ace-4992-aad7-2a94969efe75.png?v=1782893227&width=1536", "saffron, resins, flowers and fragrance"),
    ("attar-distillation-01.png", "https://cdn.shopify.com/s/files/1/0273/7727/files/attar-distillation.png?v=1781130184", "traditional attar distillation"),
    ("perfume-blending-01.png", "https://images.squarespace-cdn.com/content/v1/63837e5c32015e3db19ce17b/472fc5d5-2d46-4d34-9500-d098b2127d63/Natural%2BPerfumes%2BChange%2Bwith%2BTime2.jpeg", "artisan blending of natural perfume oils"),
    ("attar-display-01.webp", "https://eravattrading.in/cdn/shop/articles/The_History_of_Attars_in_Indian_and_Middle_Eastern_Culture.webp?v=1754639054&width=1536", "ornate attar bottle with botanical materials"),
]

def is_image(data):
    return data.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n", b"RIFF")) and len(data) > 12

manifest = ["# آرشیو تصاویر عطر و اسانس", "", "تصاویر گردآوری‌شده برای استفاده در طراحی وب‌سایت ایرانیان عطر.", "",
            "| فایل | موضوع | منبع اصلی |", "|---|---|---|"]
ok = 0
for filename, url, description in IMAGES:
    target = OUT / filename
    if target.exists() and target.stat().st_size > 1024:
        print(f"SKIP {filename} (already exists)")
    else:
        try:
            req = Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; IranianAtrImageCollector/1.0)"})
            with urlopen(req, timeout=35) as response:
                data = response.read(20_000_000)
            if not is_image(data):
                raise ValueError("response is not a recognized image")
            target.write_bytes(data)
            print(f"OK {filename}: {len(data):,} bytes")
            time.sleep(0.4)
        except Exception as exc:
            print(f"FAILED {filename}: {exc}")
    if target.exists() and target.stat().st_size > 1024:
        ok += 1
        manifest.append(f"| `{filename}` | {description} | [منبع]({url}) |")

(OUT / "README.md").write_text("\n".join(manifest) + "\n", encoding="utf-8")
print(f"Downloaded/verified: {ok}/{len(IMAGES)}")
if ok == 0:
    raise SystemExit("No images were downloaded successfully.")
