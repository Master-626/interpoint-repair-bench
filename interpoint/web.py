"""Static packet report. All captured cells stay in the local HTML."""
import hashlib
import base64
import json
from importlib.resources import files


def _sha(text):
    return base64.b64encode(hashlib.sha256(text.encode("utf-8")).digest()).decode("ascii")


def render_report(model):
    assets=files("interpoint").joinpath("assets")
    read=lambda n:assets.joinpath(n).read_text(encoding="utf-8")
    css,js=read("bench.css"),read("bench.js")
    data=json.dumps(model,separators=(",",":"),ensure_ascii=True,allow_nan=False)
    data=data.replace("<","\\u003c").replace(">","\\u003e").replace("&","\\u0026")
    return (read("bench.html").replace("{{CSS_HASH}}",_sha(css)).replace("{{JS_HASH}}",_sha(js))
            .replace("{{CSS}}",css).replace("{{JS}}",js).replace("{{DATA}}",data))
