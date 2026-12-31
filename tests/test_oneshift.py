"""Run with:  python -m unittest discover tests"""
import http.client, json, sys, tempfile, threading, unittest
from datetime import date, datetime, timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core import catalog
from core.engine import Engine
from core.reports import Reports, bounds
from core.server import App, EXTENSION_ID, make_server
from core.store import Store

T = datetime(2027, 3, 18, 21, 0)          # a Thursday
CHROME, CODE = {"exe": "chrome.exe", "name": "Google Chrome", "hwnd": 1}, {"exe": "Code.exe", "name": "Visual Studio Code", "hwnd": 2}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.s = Store(self.tmp.name); self.e = Engine(self.s); self.r = Reports(self.s)
    def tearDown(self):
        self.tmp.cleanup()
    def put(self, d, key, minutes, hour=21):
        self.s.edit_day(d).setdefault("items", {}).setdefault(key, {})[str(hour)] = minutes * 60
    def day(self, d=T.date()):
        return {k: sum(v.values()) for k, v in self.s.day(d).get("items", {}).items()}


class Counting(Base):
    def test_site_names(self):
        for given, want in {"www.youtube.com": "youtube.com", "m.youtube.com": "youtube.com", "docs.google.com": "docs.google.com", "mail.google.com": "mail.google.com",
                            "WWW.Flipkart.com": "flipkart.com", "exam.gtu.ac.in": "gtu.ac.in", "me.github.io": "me.github.io", "127.0.0.1": "localhost", "web.whatsapp.com": "whatsapp.com",
                            "ap-south-1.console.aws.amazon.com": "console.aws.amazon.com", "bad host": None, "": None, "<script>": None}.items():
            self.assertEqual(catalog.clean_site(given), want, given)
    def test_types(self):
        self.assertEqual([catalog.describe(k)[1] for k in ("site:youtube.com", "site:figma.com", "app:code.exe")], ["site", "cloud", "app"])
    def test_browser_time_is_counted_once(self):
        self.e.site_report("chrome", "www.youtube.com", False)
        self.e.tick(T, 5, CHROME, 0)
        self.assertEqual(self.day(), {"site:youtube.com": 5})
    def test_software_in_front_beats_a_tab_behind_it(self):
        self.e.site_report("chrome", "youtube.com", True)
        self.e.tick(T, 5, CODE, 0)
        self.assertEqual(self.day(), {"app:code.exe": 5})
    def test_old_or_missing_site_falls_back_to_chrome(self):
        self.e.site_report("chrome", "youtube.com", False); self.e.sites["chrome"]["at"] -= 100
        self.e.tick(T, 5, CHROME, 0)
        self.assertEqual(self.day(), {"app:chrome.exe": 5})
    def test_away_stops_counting_but_a_playing_lecture_does_not(self):
        self.e.tick(T, 5, CODE, 200)
        self.e.site_report("chrome", "nptel.ac.in", False); self.e.tick(T, 5, CHROME, 200)
        self.assertEqual(self.day(), {})
        self.e.site_report("chrome", "nptel.ac.in", True); self.e.tick(T, 5, CHROME, 200)
        self.assertEqual(self.day(), {"site:nptel.ac.in": 5})
    def test_lock_screen_and_pause_switch(self):
        self.e.tick(T, 5, {"exe": "LockApp.exe", "name": None, "hwnd": 3}, 0)
        self.s.settings["tracking"] = False; self.e.tick(T, 5, CODE, 0)
        self.assertEqual(self.day(), {})
    def test_survives_restart_and_damaged_file(self):
        self.e.tick(T, 5, CODE, 0); self.s.flush()
        self.assertEqual(Reports(Store(self.tmp.name)).today(T)["total"], 5)
        (Path(self.tmp.name) / "days" / "2027-03-18.json").write_text("{broken")
        self.assertEqual(Reports(Store(self.tmp.name)).today(T)["total"], 0)
        self.assertTrue((Path(self.tmp.name) / "days" / "2027-03-18.damaged").exists())


class Pausing(Base):
    def setUp(self):
        super().setUp()
        self.h = {"id": "a", "key": "site:youtube.com", "when": "always", "target": 3600, "baseline": 7200, "status": "active", "plan": "read", "start": "2027-03-15", "reviewed": None}
        self.s.settings["habits"] = [self.h]
    def test_asks_then_lets_you_through_then_asks_again(self):
        k = "site:youtube.com"
        self.assertTrue(self.e.should_pause(k, T)); self.assertFalse(self.e.should_pause("site:github.com", T))
        self.e.choose(k, "break", T)
        self.assertFalse(self.e.should_pause(k, T + timedelta(minutes=9))); self.assertTrue(self.e.should_pause(k, T + timedelta(minutes=11)))
        self.e.choose(k, "leave", T); self.assertTrue(self.e.should_pause(k, T))
    def test_night_only(self):
        self.h["when"] = "night"
        self.assertEqual([self.e.should_pause("site:youtube.com", T.replace(hour=x)) for x in (21, 23, 2, 6)], [False, True, True, False])
    def test_learning_is_separate_and_not_against_target(self):
        self.e.site_report("chrome", "youtube.com", False)
        self.e.choose("site:youtube.com", "learning", T); self.e.tick(T, 10, CHROME, 0)
        self.e.passes.clear(); self.e.tick(T, 5, CHROME, 0)
        self.assertEqual(self.day(), {"site:youtube.com#learning": 10, "site:youtube.com": 5})
        self.assertEqual(self.r.habit_view(self.h, T.date())["weekSec"], 5)
        self.assertEqual({i["name"]: i["cat"] for i in self.r.today(T)["items"]}, {"YouTube": "entertainment", "YouTube for learning": "learning"})


class Comparing(Base):
    def test_periods(self):
        d = date(2027, 3, 18)
        self.assertEqual(bounds("week", 0, d), (date(2027, 3, 15), date(2027, 3, 21), date(2027, 3, 8), date(2027, 3, 14)))
        self.assertEqual(bounds("month", 0, d), (date(2027, 3, 1), date(2027, 3, 31), date(2027, 2, 1), date(2027, 2, 28)))
        self.assertEqual(bounds("quarter", 0, d), (date(2027, 1, 1), date(2027, 3, 31), date(2026, 10, 1), date(2026, 12, 31)))
        self.assertEqual(bounds("quarter", -1, d)[:2], (date(2026, 10, 1), date(2026, 12, 31)))
    def test_running_week_uses_same_finished_days(self):
        for i in range(14): self.put(date(2027, 3, 8) + timedelta(days=i), "site:youtube.com", 60) if i < 11 else None
        r = self.r.report("week", 0, T.date())                      # Mon to Wed against Mon to Wed; Thursday isn't over
        self.assertEqual((r["doneDays"], r["prevEnd"], r["total"]), (3, "2027-03-10", {"now": 10800, "before": 10800}))
        self.assertIn("stayed about the same", r["verdict"]["head"])
        self.assertEqual(len(r["bars"]), 4); self.assertTrue(r["bars"][-1]["partial"])
    def test_months_compare_per_day(self):
        d = date(2027, 1, 1)
        while d <= date(2027, 2, 28): self.put(d, "site:instagram.com", 60 if d.month == 1 else 30); d += timedelta(days=1)
        r = self.r.report("month", -1, T.date())
        self.assertEqual(r["total"], {"now": 1800, "before": 3600}); self.assertIn("down from 1h to 30m a day", r["verdict"]["head"])
    def test_no_comparison_without_enough_history(self):
        for i in range(3): self.put(date(2027, 3, 14) + timedelta(days=i), "app:code.exe", 60)
        r = self.r.report("week", 0, T.date())
        self.assertFalse(r["canCompare"]); self.assertIsNone(r["total"]["before"])
    def test_first_day_of_a_week_and_empty(self):
        self.assertTrue(self.r.report("week", 0, T.date())["empty"])
        for i in range(8): self.put(date(2027, 3, 8) + timedelta(days=i), "app:code.exe", 60)
        r = self.r.report("week", 0, date(2027, 3, 15))
        self.assertFalse(r["canCompare"]); self.assertIn("started today", r["verdict"]["body"])
    def test_changing_a_category_changes_old_reports(self):
        self.put(date(2027, 3, 16), "site:youtube.com", 60); self.s.settings["categories"]["site:youtube.com"] = "learning"
        self.assertEqual(self.r.report("week", 0, T.date())["cats"]["learning"]["now"], 3600)
    def test_pause_counts_belong_to_their_own_habit(self):
        for i in range(3): self.put(date(2027, 3, 15) + timedelta(days=i), "site:youtube.com", 60)
        mk = lambda k, a, b: {"id": k, "key": "site:" + k, "when": "always", "target": 1, "baseline": 1, "status": "stopped" if b else "active", "plan": "x", "start": a, "ended": b, "reviewed": None}
        self.s.settings["habits"] = [mk("youtube.com", "2027-03-15", "2027-03-16"), mk("x.com", "2027-03-17", None)]
        for d, k in ((15, "youtube.com"), (16, "youtube.com"), (17, "x.com"), (17, "youtube.com")): self.s.edit_day(date(2027, 3, d)).setdefault("pauses", []).append(["22:00", "site:" + k, "leave"])
        self.assertEqual([h["pauses"]["leave"] for h in self.r.report("week", 0, T.date())["habits"]], [2, 1])
    def test_weekly_review_and_suggestion(self):
        for i in range(28): self.put(T.date() - timedelta(days=28 - i), "site:youtube.com", 60 if i < 14 else 120, 23)
        s = self.r.suggestions(T.date())[0]
        self.assertEqual((s["name"], s["when"], s["week"]), ("YouTube", "night", 50400)); self.assertIn("up from 7h", s["why"])
        h = {"id": "a", "key": "site:youtube.com", "when": "always", "target": 3600, "baseline": 1, "status": "active", "plan": "x", "start": "2027-03-08", "reviewed": None}
        self.assertEqual(self.r.habit_view(h, T.date())["review"]["from"], "2027-03-08"); h["reviewed"] = "2027-03-08"
        self.assertIsNone(self.r.habit_view(h, T.date())["review"])


class Security(Base):
    def setUp(self):
        super().setUp()
        self.app = App(self.s, self.e, 0, now=lambda: T); probe = make_server(self.app); self.port = probe.server_port; probe.server_close()
        self.app.port = self.port; self.srv = make_server(self.app); threading.Thread(target=self.srv.serve_forever, daemon=True).start()
    def tearDown(self):
        self.srv.shutdown(); self.srv.server_close(); super().tearDown()
    def call(self, method, path, body=None, **head):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        c.request(method, path, None if body is None else json.dumps(body), {k.replace("_", "-"): v for k, v in head.items()})
        r = c.getresponse(); return r.status, r.read()
    def test_only_this_laptop_and_our_own_pages(self):
        me, ext, js = f"http://127.0.0.1:{self.port}", f"chrome-extension://{EXTENSION_ID}", "application/json"
        self.assertEqual(self.srv.server_address[0], "127.0.0.1")
        self.assertEqual(self.call("GET", "/api/today")[0], 200)
        self.assertEqual(self.call("GET", "/api/today", Host="evil.com")[0], 403)
        self.assertEqual(self.call("POST", "/api/wipe", {"sure": "delete"}, Origin="https://evil.com", Content_Type=js)[0], 403)
        self.assertEqual(self.call("POST", "/api/wipe", {"sure": "delete"}, Origin=ext, Content_Type=js)[0], 403)
        self.assertEqual(self.call("POST", "/api/tracking", {"on": False}, Origin=me, Content_Type="text/plain")[0], 403)
        self.assertEqual(self.call("POST", "/api/ext/site", {"browser": "chrome", "host": "x.com"}, Origin="chrome-extension://" + "a" * 32, Content_Type=js)[0], 403)
        self.assertEqual(self.call("POST", "/api/ext/site", {"browser": "chrome", "host": "x.com"}, Origin=ext, Content_Type=js)[0], 200)
        self.assertEqual(self.call("GET", "/../core/store.py")[0], 404)
    def test_quit_only_from_our_own_page(self):
        hit = []; self.app.quit = lambda: hit.append(1)
        self.assertEqual(self.call("POST", "/api/quit", {}, Origin="https://evil.com", Content_Type="application/json")[0], 403); self.assertEqual(hit, [])
        self.assertEqual(self.call("POST", "/api/quit", {}, Origin=f"http://127.0.0.1:{self.port}", Content_Type="application/json")[0], 200); self.assertEqual(hit, [1])
    def test_bad_input_is_refused(self):
        me = dict(Origin=f"http://127.0.0.1:{self.port}", Content_Type="application/json")
        for path, body in [("/api/category", {"key": "../x", "cat": "learning"}), ("/api/category", {"key": "site:a.com", "cat": "zzz"}), ("/api/wipe", {}), ("/api/habit/start", {"key": "site:youtube.com", "when": "always", "target": -5, "plan": "read a page"}),
                           ("/api/habit/start", {"key": "site:youtube.com", "when": "always", "target": 5, "plan": ""})]:
            self.assertEqual(self.call("POST", path, body, **me)[0], 400, path)
        self.assertEqual(self.call("GET", "/api/report?p=week&o=5")[0], 400)
    def test_csv_cannot_run_formulas(self):
        self.s.settings["names"]["app:x.exe"] = "=cmd()"; self.put(date(2027, 3, 16), "app:x.exe", 60)
        self.assertIn(b"'=cmd()", self.call("GET", "/api/export.csv?p=week&o=0")[1])
    def test_one_habit_at_a_time_and_review_actions(self):
        me = dict(Origin=f"http://127.0.0.1:{self.port}", Content_Type="application/json")
        go = {"key": "site:youtube.com", "when": "always", "target": 7200, "plan": "read a page"}
        self.assertEqual(self.call("POST", "/api/habit/start", go, **me)[0], 200); self.assertEqual(self.call("POST", "/api/habit/start", go, **me)[0], 400)
        self.assertEqual(self.call("POST", "/api/habit/review", {"action": "tighter"}, **me)[0], 200); self.assertEqual(self.e.habit()["target"], 5400)
        self.assertEqual(self.call("POST", "/api/habit/review", {"action": "done"}, **me)[0], 200); self.assertIsNone(self.e.habit())


if __name__ == "__main__":
    unittest.main()
