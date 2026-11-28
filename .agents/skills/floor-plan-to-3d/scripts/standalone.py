"""Package the shared viewer and its plan as one offline HTML document."""

import base64
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile


STAMP = b"<!-- floor-plan-to-3d SHA-256 "
DOCTYPE = b"<!doctype html>\n"
PLAN_TAG = '<script type="application/json" id="floor-plan-data">'


def data_url(mime_type, source):
    encoded = base64.b64encode(source.encode("utf-8")).decode("ascii")
    return f"data:{mime_type};base64,{encoded}"


def viewer_document(template, plan):
    def read(name):
        return (template / name).read_text(encoding="utf-8")

    # Inline modules have no directory of their own. Give the renderer's core
    # dependency a bare name so both of its imports resolve to the same module.
    renderer = read("vendor/three.module.min.js").replace('"./three.core.min.js"', '"floor-plan-core"')
    imports = {
        "floor-plan-core": data_url("text/javascript", read("vendor/three.core.min.js")),
        "./vendor/three.module.min.js": data_url("text/javascript", renderer),
        "./navigation.js": data_url("text/javascript", read("navigation.js")),
    }
    # JSON escapes keep plan titles and notes literal even when they contain an
    # HTML closing tag. The indented plan remains independently editable.
    plan_json = json.dumps(plan, indent=2, ensure_ascii=False, allow_nan=False).replace("<", r"\u003c")
    loader = "async function openPlan() {"
    scripts = read("viewer.js")
    if scripts.count(loader) != 1:
        raise ValueError("The viewer template is missing its plan loader")
    scripts = scripts.replace(loader, loader + """
  const embedded = document.getElementById('floor-plan-data');
  if (embedded) {
    startViewer(JSON.parse(embedded.textContent));
    return;
  }""")
    index = read("index.html")
    # The shared folder template has an explanatory script for local files.
    # The standalone document can open directly and does not need this message.
    index, hints = re.subn(r"<script>\s*if \(location\.protocol === 'file:'\).*?</script>\s*",
                           "", index, flags=re.DOTALL)
    style_link = '<link rel="stylesheet" href="./style.css">'
    module_tag = '<script type="module" src="./viewer.js"></script>'
    if hints != 1 or style_link not in index or module_tag not in index:
        raise ValueError("The viewer template is missing a required standalone entry point")
    index = index.replace(style_link, "<style>\n" + read("style.css") + "</style>")
    modules = json.dumps({"imports": imports}, separators=(",", ":"))
    licenses = read("vendor/LICENSE-three.txt")
    index = index.replace(module_tag, f'{PLAN_TAG}\n{plan_json}\n</script>\n'
                          f'<script type="text/plain" id="three-license">{licenses}</script>\n'
                          f'<script type="importmap">{modules}</script>\n<script type="module">{scripts}</script>')
    doctype, body = index.encode("utf-8", errors="backslashreplace").split(b"\n", 1)
    if doctype + b"\n" != DOCTYPE:
        raise ValueError("The viewer template must start with an HTML doctype")
    return DOCTYPE + STAMP + shell_digest(body) + b" -->\n" + body


def shell_digest(body):
    # Owners may edit the plan block. Other changes to their HTML should be
    # preserved when they next export a revision under the same filename.
    before, tag, rest = body.partition(PLAN_TAG.encode("ascii"))
    _, close, after = rest.partition(b"</script>")
    if not tag or not close:
        return None
    return hashlib.sha256(before + tag + close + after).hexdigest().encode("ascii")


def is_generated(document):
    prefix = DOCTYPE + STAMP
    if not document.startswith(prefix):
        return False
    digest, separator, body = document[len(prefix):].partition(b" -->\n")
    return bool(separator) and digest == shell_digest(body)


def write_viewer_html(template, plan, target):
    if target.suffix.lower() != ".html" or target.is_symlink():
        raise ValueError(f"{target}: choose an HTML file with a .html extension")
    target = target.resolve()
    if template in target.parents:
        raise ValueError(f"{target}: choose a file outside the viewer template")
    if target.exists() and (not target.is_file() or not is_generated(target.read_bytes())):
        raise ValueError(f"{target}: contains other or modified content; choose a new filename")

    document = viewer_document(template, plan)
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".floor-plan-export-", dir=target.parent) as directory:
        ready = Path(directory) / "viewer.html"
        ready.write_bytes(document)
        if target.exists():
            os.chmod(ready, stat.S_IMODE(target.stat().st_mode))
        os.replace(ready, target)
