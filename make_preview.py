"""Generate an offline preview from the same API results and compiled OpenUI UI."""
import base64
import json
from pathlib import Path
import re
import sys
from main import cases, get_case
from monid_ocr import PNG, STATE

dist = Path(__file__).parent / "ui" / "dist"
body = (dist / "index.html").read_text()
def escape_script(s):
    return re.sub(r"</script", r"<\\/script", s, flags=re.IGNORECASE)
if STATE.exists():
    raise SystemExit("Move the local Monid result file aside before generating a shareable simulation preview.")
payload = json.dumps({lang: {key: get_case(key, lang) for key in (*cases, "monid")} for lang in ("en", "fi")}, ensure_ascii=False).replace("<", "\\u003c")
src = re.search(r'<script type="module" crossorigin src="/([^"]+)"></script>', body)
assert src is not None
image = "data:image/png;base64," + base64.b64encode(PNG.read_bytes()).decode("ascii")
script = '<script>window.KUITTIVAHTI_PREVIEW=' + payload + ';window.KUITTIVAHTI_SAMPLE=' + json.dumps(image) + ';</script>'
script += '<script type="module">' + escape_script((dist / src[1]).read_text()) + '</script>'
body = body.replace(src[0], "").replace("</body>", script + "</body>")
body = re.sub(r'<link rel="stylesheet" crossorigin href="/([^"]+)">',
              lambda m: "<style>" + (dist / m[1]).read_text() + "</style>",body)
assert "window.KUITTIVAHTI_PREVIEW=" in body and 'href="/assets/' not in body
notice = Path(__file__).with_name("THIRD_PARTY_NOTICES.txt").read_text().replace("-->", "- ->")
output = Path(sys.argv[1]) if len(sys.argv) > 1 else dist.parent.parent / "Receipt-Check-FI-EN-Preview.html"
output.write_text(body + "\n<!-- Third-party notices\n" + notice + "\n-->\n")
