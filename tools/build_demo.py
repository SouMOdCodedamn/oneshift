"""Builds docs/, the live demo for GitHub Pages: the real dashboard, with made-up data and no app behind it.

    python tools/build_demo.py
"""
import json, shutil, sys, tempfile
from datetime import datetime
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from core import sample
from core.engine import Engine
from core.server import App
from core.store import Store

REPO = "https://github.com/SouMOdCodedamn/oneshift"
now = datetime.now().replace(hour=21, minute=10, second=0, microsecond=0)
data = {}
with tempfile.TemporaryDirectory() as folder:
    store = Store(folder)
    sample.fill(store, now)
    app = App(store, Engine(store), 0, demo=True, now=lambda: now)
    state = {"tracking": True, "demo": True, "folder": "C:\\Users\\you\\OneShift Data", "autostart": None, "extension": True}
    for path in ("/api/today", "/api/habits"):
        data[path] = {**app.get(path, {}), "state": state}
    data["/api/settings"] = state
    for period, back in (("week", 9), ("month", 5), ("quarter", 1)):
        for o in range(back + 1):
            r = app.get("/api/report", {"p": [period], "o": [str(-o)]})
            r["hasEarlier"] = r["hasEarlier"] and o < back
            data[f"/api/report?p={period}&o={-o}"] = r

docs = ROOT / "docs"
docs.mkdir(exist_ok=True)
for name in ("app.js", "geist.woff2", "FONT-LICENSE.txt"):
    shutil.copy(ROOT / "web" / name, docs / name)
(docs / "style.css").write_text((ROOT / "web" / "style.css").read_text("utf-8").replace("url(/geist", "url(geist"), "utf-8")
page = (ROOT / "web" / "index.html").read_text("utf-8")
page = page.replace('href="/style.css"', 'href="style.css"').replace('<script src="/app.js"></script>', '<script src="demo.js"></script>\n<script src="app.js"></script>')
page = page.replace("<title>OneShift</title>", '<title>OneShift demo</title>\n<meta name="description" content="See where your laptop time goes, then change one habit at a time. Demo with sample data.">')
page = page.replace('<p id="status"></p>', f'<p id="status"></p>\n  <a class="get" href="{REPO}">Get OneShift</a>')
(docs / "index.html").write_text(page, "utf-8")
(docs / ".nojekyll").write_text("")
(docs / "demo.js").write_text("""// Stands in for the app on your laptop: answers the dashboard from the sample data below. Nothing is saved or sent.
"use strict";
const DEMO = """ + json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + """;
const answer = (body) => ({ ok: true, json: async () => JSON.parse(JSON.stringify(body)) });
window.fetch = async (path, options) => {
  if (!options || !options.method) return answer(DEMO[path]);
  const body = JSON.parse(options.body);
  if (path === "/api/rating") DEMO["/api/today"].today.rating = body.value;
  else if (path === "/api/tracking") for (const s of [DEMO["/api/settings"], DEMO["/api/today"].state]) s.tracking = body.on;
  else {
    const box = document.createElement("div");
    box.className = "toast"; box.setAttribute("role", "status"); box.textContent = "This is the demo, so that change isn't kept.";
    document.body.append(box); setTimeout(() => box.remove(), 3500);
  }
  return answer({ ok: true });
};
document.documentElement.classList.add("demo");
""", "utf-8")
print("docs/ is ready,", round(sum(f.stat().st_size for f in docs.iterdir()) / 1024), "KB")
