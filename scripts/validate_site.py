from html.parser import HTMLParser
from pathlib import Path
import re, sys
ROOT = Path(__file__).resolve().parents[1]
class Refs(HTMLParser):
    def __init__(self): super().__init__(); self.refs=[]
    def handle_starttag(self, tag, attrs):
        d=dict(attrs)
        for k in ("href","src"):
            v=d.get(k)
            if v: self.refs.append(v)
errors=[]
for html in ROOT.glob("*.html"):
    parser=Refs(); parser.feed(html.read_text(encoding="utf-8"))
    for ref in parser.refs:
        if ref.startswith(("http://","https://","mailto:","tel:","#","data:")): continue
        path=ref.split("#",1)[0].split("?",1)[0]
        if not path: continue
        target=(ROOT / path)
        if not target.exists(): errors.append(f"{html.name}: missing {ref}")
css=ROOT/"assets/css/site.css"
for ref in re.findall(r"url\\(['\\\"]?([^)'\\\"]+)", css.read_text(encoding="utf-8")):
    if ref.startswith(("http://","https://","data:")): continue
    if not (css.parent/ref).exists(): errors.append(f"site.css: missing {ref}")
js=(ROOT/"assets/js/site.js").read_text(encoding="utf-8")
for ref in re.findall(r'image:"([^" ]+\\.webp)"',js):
    if not (ROOT/"assets/images"/ref).exists(): errors.append(f"site.js: missing image {ref}")
if errors:
    print("SITE VALIDATION FAILED")
    print("\\n".join(errors))
    sys.exit(1)
print("SITE VALIDATION PASSED")
print(f"Checked {len(list(ROOT.glob('*.html')))} HTML pages, CSS font assets and product image references.")
