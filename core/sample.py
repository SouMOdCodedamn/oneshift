"""Made-up data for --demo, so you can see the reports before you have three months of your own."""
import random
from datetime import timedelta


def fill(store, now):
    store.wipe()
    r, today = random.Random(7), now.date()
    habit_start = today - timedelta(days=today.weekday() + 42)
    for back in range(200, -1, -1):
        d = today - timedelta(days=back)
        weekend, after = d.weekday() >= 5, (d - habit_start).days
        items = {}

        def put(key, minutes, hours):
            minutes = max(0, minutes * r.uniform(.55, 1.4))
            for h in hours:
                sec = min(3300, minutes * 60 / len(hours) * r.uniform(.5, 1.5))
                if sec > 40 and (back or h < now.hour):
                    items.setdefault(key, {})[str(h)] = round(sec)
        yt = 78 if after < 0 else max(26, 70 - after * 1.05)
        put("site:youtube.com", yt * (1.5 if weekend else 1), [21, 22, 23, 0])
        put("site:youtube.com#learning", 14 if after < 0 else 26, [16, 17])
        put("site:instagram.com", 24 + back * .05, [13, 20, 23])
        put("app:code.exe", (62 if after < 0 else 84) * (.6 if weekend else 1), [11, 15, 18, 19])
        put("site:github.com", 24, [11, 18])
        put("site:claude.ai", 34, [12, 18, 19])
        put("site:docs.google.com", 18, [10, 14])
        put("site:leetcode.com", 16 if after < 0 else 27, [9, 17])
        put("site:tryhackme.com", 19, [14, 15])
        put("app:whatsapp.exe", 22, [9, 13, 21])
        put("site:google.com", 12, [10, 16, 20])
        put("site:mail.google.com", 7, [9])
        put("app:explorer.exe", 6, [12])
        if r.random() < .35: put("app:vlc.exe", 55, [22, 23])
        if r.random() < .3: put("site:figma.com", 40, [17, 18])
        if r.random() < .25: put("site:netflix.com", 60, [22, 23])
        if r.random() < .4: put("app:winword.exe", 28, [11])
        day = store.edit_day(d)
        day["items"] = items
        pull = sum(sum(v.values()) for k, v in items.items() if k in ("site:youtube.com", "site:instagram.com", "site:netflix.com", "app:vlc.exe"))
        if back and r.random() < .8:
            day["rating"] = "yes" if pull / 60 < 120 + r.uniform(-45, 45) else "no"
        if after >= 0:
            day["pauses"] = [["22:%02d" % r.randrange(60), "site:youtube.com", r.choices(["leave", "learning", "break"], [38, 24, 38])[0]] for _ in range(r.randint(1, 4))]
    store.settings["habits"] = [{"id": "sample", "key": "site:youtube.com", "when": "always", "target": 6 * 3600, "baseline": 10 * 3600, "status": "active",
                                 "plan": "When I open YouTube without a reason, I'll solve one LeetCode easy first.", "start": habit_start.isoformat(),
                                 "reviewed": (today - timedelta(days=today.weekday() + 7)).isoformat()}]
    from .reports import Reports
    h = store.settings["habits"][0]
    before = store.range(habit_start - timedelta(days=28), habit_start - timedelta(days=1))
    h["baseline"] = round(Reports(store).habit_seconds(h, before) / 4)
    h["target"] = round(h["baseline"] * .6 / 1800) * 1800
    store.save_settings()
    store.flush()
