"""The dashboard server. It listens only on this laptop (127.0.0.1) and refuses everything it doesn't recognise:
  * Host check      -> a website can't reach it by pointing its own name at your laptop (DNS rebinding)
  * Origin check    -> a website you visit can't send it commands (CSRF); only the dashboard and our extension can
"""
import csv, io, json, re, secrets, sys
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from . import catalog
from .reports import Reports

WEB = Path(__file__).resolve().parent.parent / "web"
FILES = {"/": ("index.html", "text/html; charset=utf-8"), "/app.js": ("app.js", "text/javascript; charset=utf-8"),
         "/style.css": ("style.css", "text/css; charset=utf-8"), "/geist.woff2": ("geist.woff2", "font/woff2")}
VERSION = "1.1"
EXTENSION_ID = json.loads((WEB.parent / "extension" / "id.json").read_text())["id"]


class Bad(Exception):
    pass


class App:
    """Everything the dashboard and the extension can ask for."""
    def __init__(self, store, engine, port, demo=False, autostart=None, now=datetime.now, minimise=None):
        self.store, self.engine, self.port, self.demo = store, engine, port, demo
        self.reports, self.autostart, self.now, self.minimise = Reports(store), autostart, now, minimise
        self.token = secrets.token_hex(16)            # used only by our own pause window
        self.extension_seen = None
        self.quit = None                              # set by app.py

    # ---- reading
    def get(self, path, q):
        now = self.now()
        if path == "/api/ping":
            return {"app": "OneShift", "version": VERSION}
        if path == "/api/today":
            first = self.store.first_day()
            return {"today": self.reports.today(now), "habits": self.reports.habits(now.date()), "state": self.state(now),
                    "dayNumber": (now.date() - first).days + 1 if first else 1}
        if path == "/api/report":
            p = q.get("p", ["week"])[0]
            off = q.get("o", ["0"])[0]
            if p not in ("week", "month", "quarter") or not re.fullmatch(r"-?\d{1,3}", off) or int(off) > 0:
                raise Bad("unknown report")
            return self.reports.report(p, int(off), now.date())
        if path == "/api/habits":
            return {"habits": self.reports.habits(now.date()), "suggestions": self.reports.suggestions(now.date()), "state": self.state(now)}
        if path == "/api/settings":
            return self.state(now)
        raise KeyError(path)

    def state(self, now):
        seen = self.extension_seen
        return {"tracking": self.store.settings["tracking"], "demo": self.demo, "folder": str(self.store.root),
                "autostart": self.autostart() if self.autostart and not self.demo else None,
                "extension": bool(seen and (now - seen).total_seconds() < 90)}

    # ---- changing
    def post(self, path, d):
        now, s = self.now(), self.store.settings
        if path == "/api/ext/site":
            self.extension_seen = now
            host, browser = d.get("host"), d.get("browser")
            if browser not in ("chrome", "edge", "brave") or not (host is None or isinstance(host, str)):
                raise Bad("bad site")
            self.engine.site_report(browser, host, d.get("audible"))
            site = self.engine.sites[browser]["site"]
            key = f"site:{site}" if site else None
            return {"pause": key if key and self.engine.should_pause(key, now) else None}
        if path == "/api/ext/info":
            return self.pause_info(self.key(d), now)
        if path == "/api/ext/choice":
            key = self.key(d)
            try:
                self.engine.choose(key, d.get("choice"), now)
            except ValueError as e:
                raise Bad(str(e))
            f = self.engine.front
            if d["choice"] == "leave" and key.startswith("app:") and self.minimise and d.get("hwnd") and f and f["hwnd"] == d["hwnd"]:
                self.minimise(f["hwnd"])
            return {"ok": True}
        if path == "/api/rating":
            if d.get("value") not in ("yes", "no", None):
                raise Bad("bad rating")
            with self.store.lock:
                self.store.edit_day(now.date())["rating"] = d["value"]
            self.store.flush()
            return {"ok": True}
        if path == "/api/category":
            if d.get("cat") not in catalog.CATEGORIES:
                raise Bad("unknown category")
            s["categories"][self.key(d)] = d["cat"]
        elif path == "/api/tracking":
            s["tracking"] = bool(d.get("on"))
        elif path == "/api/autostart":
            if self.autostart and not self.demo:
                self.autostart(bool(d.get("on")))
        elif path == "/api/quit":
            if self.quit:
                self.quit()
        elif path == "/api/habit/start":
            self.start_habit(d, now)
        elif path == "/api/habit/review":
            self.review(d, now)
        elif path == "/api/wipe":
            if d.get("sure") != "delete":
                raise Bad("not confirmed")
            self.store.wipe()
            self.engine.passes.clear()
        else:
            raise KeyError(path)
        self.store.save_settings()
        return {"ok": True}

    @staticmethod
    def key(d):
        if not catalog.valid_key(d.get("key")):
            raise Bad("bad name")
        return d["key"]

    def start_habit(self, d, now):
        s, key, when = self.store.settings, self.key(d), d.get("when")
        target, plan = d.get("target"), " ".join(str(d.get("plan", "")).split())[:200]
        if when not in ("always", "night") or not isinstance(target, (int, float)) or not 0 <= target <= 604800:
            raise Bad("bad habit")
        if len(plan) < 5:
            raise Bad("Write what you'll do instead. That sentence is what you'll see at the moment you need it.")
        if self.engine.habit():
            raise Bad("Finish or stop the current habit first. One at a time.")
        s["habits"].append({"id": secrets.token_hex(4), "key": key, "when": when, "plan": plan, "target": int(target), "status": "active",
                            "baseline": self.reports.baseline(key, when, now.date()), "start": now.date().isoformat(), "reviewed": None})

    def review(self, d, now):
        h = self.engine.habit()
        if not h:
            raise Bad("no active habit")
        act, view = d.get("action"), self.reports.habit_view(h, now.date())
        if act not in ("keep", "tighter", "easier", "done", "stop"):
            raise Bad("unknown action")
        if act == "tighter":
            h["target"] = int(h["target"] * .75)
        if act == "easier":
            h["target"] = min(int(h["target"] * 1.25), max(h["baseline"], h["target"]))
        if act in ("done", "stop"):
            h.update(status="kept" if act == "done" else "stopped", ended=now.date().isoformat(), final=view["latest"])
        if view["review"]:
            h["reviewed"] = view["review"]["from"]

    def pause_info(self, key, now):
        h = self.engine.habit()
        if not h or h["key"] != key:
            raise Bad("no pause for this")
        v = self.reports.habit_view(h, now.date())
        with self.store.lock:
            day = self.store.day(now.date())
            stops = sum(1 for _, k, _ in day.get("pauses", []) if k == key)
        return {"name": v["name"], "today": self.reports.habit_seconds(h, [(now.date(), day)]), "week": v["weekSec"], "target": h["target"],
                "plan": h["plan"], "when": h["when"], "stops": stops, "isApp": key.startswith("app:")}

    def csv(self, q):
        r = self.get("/api/report", q)
        buf = io.StringIO()
        out = csv.writer(buf)
        unit = "minutes per day" if r["perDay"] else "minutes"
        out.writerow(["Name", "Type", "Category", f"Now ({unit})", f"Before ({unit})", "Change"])
        kinds = {"site": "Website", "cloud": "Cloud app", "app": "Software"}
        for i in r["items"]:
            name = "'" + i["name"] if i["name"][:1] in "=+-@\t" else i["name"]      # stop Excel running a name as a formula
            b = i["before"]
            out.writerow([name, kinds[i["type"]], i["cat"], round(i["now"] / 60, 1), "" if b is None else round(b / 60, 1), "" if b is None else round((i["now"] - b) / 60, 1)])
        return buf.getvalue().encode("utf-8-sig"), f"oneshift-{r['period']}-{r['start']}.csv"


def make_server(app):
    hosts = {f"127.0.0.1:{app.port}", f"localhost:{app.port}"}
    origins = {f"http://{h}" for h in hosts}
    ext = f"chrome-extension://{EXTENSION_ID}"

    class Handler(BaseHTTPRequestHandler):
        server_version, sys_version = "OneShift", ""

        def log_message(self, *a):
            pass

        def send(self, code, body, kind="application/json; charset=utf-8", extra=()):
            if not isinstance(body, bytes):
                body = json.dumps(body, ensure_ascii=False).encode()
            self.send_response(code)
            for k, v in [("Content-Type", kind), ("Content-Length", str(len(body))), ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"),
                         ("X-Frame-Options", "DENY"), ("Referrer-Policy", "no-referrer"),
                         ("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; connect-src 'self'; img-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"), *extra]:
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def run(self, job):
            try:
                if self.headers.get("Host") not in hosts:
                    return self.send(403, {"error": "refused"})
                job()
            except Bad as e:
                self.send(400, {"error": str(e)})
            except KeyError:
                self.send(404, {"error": "not found"})
            except (ConnectionError, BrokenPipeError):
                pass

        def do_GET(self):
            def job():
                u = urlparse(self.path)
                if u.path in FILES:
                    f, kind = FILES[u.path]
                    return self.send(200, (WEB / f).read_bytes(), kind)
                if u.path == "/api/export.csv":
                    data, name = app.csv(parse_qs(u.query))
                    return self.send(200, data, "text/csv; charset=utf-8", [("Content-Disposition", f'attachment; filename="{name}"')])
                self.send(200, app.get(u.path, parse_qs(u.query)))
            self.run(job)

        def do_POST(self):
            def job():
                path, origin = urlparse(self.path).path, self.headers.get("Origin")
                mine = secrets.compare_digest(self.headers.get("X-OneShift", ""), app.token)
                allowed = mine or (origin == ext if path.startswith("/api/ext/") else origin in origins)
                if not allowed or not (self.headers.get("Content-Type") or "").startswith("application/json"):
                    return self.send(403, {"error": "refused"})
                size = int(self.headers.get("Content-Length") or 0)
                if not 0 < size <= 16384:
                    return self.send(413, {"error": "too large"})
                try:
                    data = json.loads(self.rfile.read(size))
                    assert isinstance(data, dict)
                except (ValueError, AssertionError):
                    raise Bad("not JSON")
                self.send(200, app.post(path, data))
            self.run(job)

    ThreadingHTTPServer.daemon_threads = True
    ThreadingHTTPServer.allow_reuse_address = sys.platform != "win32"   # on Windows, reuse would let another program share the port
    return ThreadingHTTPServer(("127.0.0.1", app.port), Handler)
