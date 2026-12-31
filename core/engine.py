"""Decides what each few seconds should be counted as, and when to ask "why are you opening this?"."""
import time
from datetime import timedelta
from . import catalog

IDLE_LIMIT = 180                               # 3 minutes without mouse or keyboard = you're away
SITE_FRESH = 75                                # the extension checks in every 30 s; older than this = don't trust it
PASS_MINUTES = {"learning": 45, "break": 10}
NIGHT = set(range(23, 24)) | set(range(0, 5))  # 11 pm to 5 am


class Engine:
    def __init__(self, store):
        self.store = store
        self.sites = {}                        # browser -> what tab is in front
        self.passes = {}                       # key -> {"choice", "until"}
        self.current = None
        self.front = None                      # last foreground window, used by "close it"

    # ---- counting -------------------------------------------------------
    def site_report(self, browser, host, audible):
        self.sites[browser] = {"site": catalog.clean_site(host) if host else None, "audible": bool(audible), "at": time.monotonic()}

    def key_for(self, exe):
        """One place decides the key, so a website is never counted twice (once as Chrome, once as the site)."""
        exe = exe.lower()
        if exe in catalog.IGNORE:
            return None, False
        browser = catalog.BROWSERS.get(exe)
        if browser:
            s = self.sites.get(browser)
            if s and s["site"] and time.monotonic() - s["at"] <= SITE_FRESH:
                return "site:" + s["site"], s["audible"]
        return "app:" + exe, exe in catalog.VIDEO_APPS

    def tick(self, now, seconds, front, idle):
        """front = {"exe","name","hwnd"} or None. Returns the key that was counted."""
        self.front, self.current = front, None
        if not front or not self.store.settings["tracking"]:
            return None
        key, playing = self.key_for(front["exe"])
        if not key or (idle > IDLE_LIMIT and not playing):   # a playing lecture counts even if you don't touch the mouse
            return None
        if key.startswith("app:") and front.get("name") and front["exe"].lower() not in catalog.APPS:
            if self.store.settings["names"].get(key) != front["name"]:
                self.store.settings["names"][key] = front["name"]
                self.store.save_settings()
        self.current = key
        p = self.active_pass(key, now)
        self.store.add(now, key + ("#learning" if p and p["choice"] == "learning" else ""), seconds)
        return key

    # ---- the pause ------------------------------------------------------
    def habit(self):
        return next((h for h in self.store.settings["habits"] if h["status"] == "active"), None)

    def active_pass(self, key, now):
        p = self.passes.get(key)
        return p if p and p["until"] > now else None

    def should_pause(self, key, now):
        h = self.habit()
        if not h or h["key"] != key or not self.store.settings["tracking"]:
            return False
        if h["when"] == "night" and now.hour not in NIGHT:
            return False
        return not self.active_pass(key, now)

    def choose(self, key, choice, now):
        if choice not in ("leave", "learning", "break"):
            raise ValueError("unknown choice")
        with self.store.lock:
            self.store.edit_day(now.date()).setdefault("pauses", []).append([now.strftime("%H:%M"), key, choice])
        self.passes.pop(key, None)
        if choice in PASS_MINUTES:
            self.passes[key] = {"choice": choice, "until": now + timedelta(minutes=PASS_MINUTES[choice])}
        self.store.flush()
