from html.parser import HTMLParser
from pathlib import Path
import re, sys

ROOT = Path(__file__).resolve().parents[1]

class Refs(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs = []
    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        for key in ("href", "src"):
            value = d.get(key)
            if value:
                self.refs.append(value)

errors = []
for html in ROOT.glob("*.html"):
    parser = Refs()
    parser.feed(html.read_text(encoding="utf-8"))
    for ref in parser.refs:
        if ref.startswith(("http://", "https://", "mailto:", "tel:", "#", "data:")):
            continue
        path = ref.split("#", 1)[0].split("?", 1)[0]
        if path and not (ROOT / path).exists():
            errors.append(f"{html.name}: missing {ref}")

css = ROOT / "assets/css/site.css"
for font in ("../fonts/Vazirmatn-Regular.woff2", "../fonts/Vazirmatn-Medium.woff2",
             "../fonts/Vazirmatn-Bold.woff2", "../fonts/Vazirmatn-ExtraBold.woff2"):
    if not (css.parent / font).exists():
        errors.append(f"site.css: missing {font}")

js = (ROOT / "assets/js/site.js").read_text(encoding="utf-8")
for image in re.findall(r'image:"([^"]+\.webp)"', js):
    if not (ROOT / "assets/images" / image).exists():
        errors.append(f"site.js: missing image {image}")

if errors:
    print("SITE VALIDATION FAILED")
    print("\n".join(errors))
    sys.exit(1)

print("SITE VALIDATION PASSED")
print(f"Checked {len(list(ROOT.glob('*.html')))} HTML pages, font assets and product image references.")
