"""Weekly, monthly and 3-month reports.

Fairness rules, so the comparison never flatters or scares you by accident:
  * a running period is compared with the SAME NUMBER of days of the period before, and today (not finished) is left out
  * months have different lengths, so month and 3-month reports compare time PER DAY
  * if the earlier period has too few tracked days, there is no comparison at all
"""
from collections import defaultdict
from datetime import date, timedelta
from . import catalog
from .engine import NIGHT

PULL = catalog.PULL
D = timedelta(days=1)


def hm(sec):
    m = round(abs(sec) / 60)
    return f"{m}m" if m < 60 else f"{m // 60}h" + (f" {m % 60}m" if m % 60 else "")


def month_add(d, n):
    y, m = divmod(d.year * 12 + d.month - 1 + n, 12)
    return date(y, m + 1, 1)


def bounds(period, offset, today):
    if period == "week":
        s = today - timedelta(days=today.weekday()) + timedelta(weeks=offset)
        return s, s + 6 * D, s - 7 * D, s - D
    span = 1 if period == "month" else 3
    s = month_add(today.replace(day=1), offset * span - (span - 1))
    return s, month_add(s, span) - D, month_add(s, -span), s - D


class Reports:
    def __init__(self, store):
        self.store = store

    # ---- reading --------------------------------------------------------
    def info(self, raw):
        """stored key -> (row id, name, type, category)"""
        base, _, tag = raw.partition("#")
        name, kind, cat = catalog.describe(base, self.store.settings["names"])
        cat = self.store.settings["categories"].get(base, cat)
        if tag == "learning" and cat != "learning":
            return raw, f"{name} for learning", kind, "learning"
        return base, name, kind, cat

    def totals(self, days):
        """row id -> seconds; plus category, type, late-night totals"""
        rows, cats, kinds, late = defaultdict(float), defaultdict(float), defaultdict(float), 0
        for _, day in days:
            for raw, hours in day.get("items", {}).items():
                rid, _, kind, cat = self.info(raw)
                t = sum(hours.values())
                rows[rid] += t; cats[cat] += t; kinds[kind] += t
                if cat in PULL:
                    late += sum(v for h, v in hours.items() if int(h) in NIGHT)
        return rows, cats, kinds, late

    @staticmethod
    def tracked(days):
        return sum(1 for _, d in days if d.get("items"))

    # ---- the report -----------------------------------------------------
    def report(self, period, offset, today):
        with self.store.lock:
            return self._report(period, offset, today)

    def _report(self, period, offset, today):
        s, e, ps, pe = bounds(period, offset, today)
        first = self.store.first_day() or today
        running = s <= today <= e
        last = today if running else e
        done_end = today - D if running else e                       # finished days only
        cur_start = max(s, first)
        done = self.store.range(cur_start, done_end) if done_end >= cur_start else []
        shown = self.store.range(cur_start, last) if last >= cur_start else []
        n = (done_end - s).days + 1
        prev_end = min(ps + (n - 1) * D, pe) if running else pe
        prev = self.store.range(max(ps, first), prev_end) if n > 0 and prev_end >= max(ps, first) else []
        need = 0.6 * ((prev_end - ps).days + 1)
        can_compare = bool(done) and bool(prev) and self.tracked(prev) >= max(1, need) and self.tracked(done) >= max(1, 0.6 * len(done))

        per_day = period != "week"
        a, b = (max(1, len(done)), max(1, len(prev))) if per_day else (1, 1)
        base = done or shown
        a = a if done or not per_day else max(1, len(shown))
        rows, cats, kinds, late = self.totals(base)
        prow, pcat, pkind, plate = self.totals(prev) if can_compare else ({}, {}, {}, 0)

        items, ids = [], {}
        for _, day in base + (prev if can_compare else []):
            for raw in day.get("items", {}):
                rid, name, kind, cat = self.info(raw)
                ids[rid] = (name, kind, cat)
        for rid, (name, kind, cat) in ids.items():
            now, before = rows.get(rid, 0) / a, prow.get(rid, 0) / b
            if now + before >= 30:
                items.append({"id": rid, "name": name, "type": kind, "cat": cat, "now": round(now), "before": round(before) if can_compare else None})
        items.sort(key=lambda r: -(r["now"] + (r["before"] or 0)))

        out = {
            "period": period, "offset": offset, "start": s.isoformat(), "end": e.isoformat(), "running": running,
            "doneEnd": done_end.isoformat() if done else None, "doneDays": len(done), "perDay": per_day,
            "prevStart": ps.isoformat(), "prevEnd": prev_end.isoformat() if n > 0 else pe.isoformat(), "canCompare": can_compare,
            "hasEarlier": first < s, "empty": not shown or self.tracked(shown) == 0,
            "total": self.pair(sum(rows.values()), sum(prow.values()), a, b, can_compare),
            "cats": {c: self.pair(cats.get(c, 0), pcat.get(c, 0), a, b, can_compare) for c in catalog.CATEGORIES},
            "types": {k: self.pair(kinds.get(k, 0), pkind.get(k, 0), a, b, can_compare) for k in ("site", "cloud", "app")},
            "late": self.pair(late, plate, a, b, can_compare),
            "items": items, "bars": self.bars(period, shown, s, last, today), "heat": self.heat(shown),
            "goodbad": self.good_bad(shown), "habits": self.habits_between(s, last, today, shown),
        }
        out["verdict"] = self.verdict(out, first, ps)
        return out

    @staticmethod
    def pair(now, before, a, b, ok):
        return {"now": round(now / a), "before": round(before / b) if ok else None}

    def by_cat(self, day):
        out = dict.fromkeys(catalog.CATEGORIES, 0)
        for raw, hours in day.get("items", {}).items():
            out[self.info(raw)[3]] += sum(hours.values())
        return {k: round(v) for k, v in out.items()}

    def bars(self, period, shown, s, last, today):
        have = dict((d, day) for d, day in shown)
        if period != "quarter":
            d, out = s, []
            while d <= last:
                out.append({"from": d.isoformat(), "to": d.isoformat(), "cats": self.by_cat(have.get(d, {})), "partial": d == today})
                d += D
            return out
        out, d = [], s - timedelta(days=s.weekday())                  # 3 months = one bar per week, as average per day
        while d <= last:
            days = [(x, have[x]) for x in (d + i * D for i in range(7)) if x in have]
            sums = dict.fromkeys(catalog.CATEGORIES, 0)
            for _, day in days:
                for c, v in self.by_cat(day).items():
                    sums[c] += v
            if days:
                out.append({"from": days[0][0].isoformat(), "to": days[-1][0].isoformat(), "partial": days[-1][0] == today,
                            "cats": {c: round(v / len(days)) for c, v in sums.items()}})
            d += timedelta(days=7)
        return out

    def heat(self, days):
        """Average minutes on social + entertainment for each weekday and hour."""
        grid, count = [[0.0] * 24 for _ in range(7)], [0] * 7
        for d, day in days:
            if not day.get("items"):
                continue
            count[d.weekday()] += 1
            for raw, hours in day["items"].items():
                if self.info(raw)[3] in PULL:
                    for h, v in hours.items():
                        grid[d.weekday()][int(h)] += v
        return [[round(v / 60 / count[i], 1) if count[i] else None for v in row] for i, row in enumerate(grid)]

    def pauses(self, days, h=None):
        """How the "why?" moments ended; for one habit, only its own, while it was running."""
        out = {"leave": 0, "learning": 0, "break": 0}
        for d, day in days:
            for _, key, choice in day.get("pauses", []):
                if h is None or (key == h["key"] and h["start"] <= d.isoformat() <= (h.get("ended") or "9999")):
                    out[choice] += 1
        return out

    def good_bad(self, days):
        g = [d for _, d in days if d.get("rating") == "yes" and d.get("items")]
        b = [d for _, d in days if d.get("rating") == "no" and d.get("items")]
        if min(len(g), len(b)) < 3:                                   # too few to say anything honest
            return {"yes": len(g), "no": len(b), "cats": None}
        avg = lambda ds: {c: round(sum(self.by_cat(d)[c] for d in ds) / len(ds)) for c in catalog.CATEGORIES}
        return {"yes": len(g), "no": len(b), "cats": {"yes": avg(g), "no": avg(b)}}

    # ---- plain-language verdict ------------------------------------------
    def verdict(self, r, first, ps):
        unit = " a day" if r["perDay"] else ""
        if r["empty"]:
            return {"head": "Nothing recorded for these days.", "body": "Pick another period, or leave OneShift running and come back."}
        if not r["canCompare"]:
            top = next((i for i in r["items"]), None)
            head = f"{top['name']} took the most time: {hm(top['now'])}{unit}." if top else "Not much recorded yet."
            word = {"week": "week", "month": "month", "quarter": "3 months"}[r["period"]]
            if r["running"] and not r["doneDays"]:
                body = "This period started today, so there is nothing finished to compare yet. Go back one step for the last full report."
            else:
                body = f"There aren't enough recorded days in the {word} before to compare with, so this report shows only what happened."
            return {"head": head, "body": body}
        moves = sorted((i for i in r["items"] if i["cat"] in PULL), key=lambda i: -abs(i["now"] - i["before"]))
        habit = next((h for h in r["habits"] if h["status"] == "active"), None)
        lead = next((i for i in moves if habit and i["id"] == habit["key"]), None) or (moves[0] if moves else None)
        floor = 180 if r["perDay"] else 900
        pull = [sum(r["cats"][c][t] for c in PULL) for t in ("now", "before")]
        if lead and abs(lead["now"] - lead["before"]) >= floor:
            head = f"{lead['name']} went {'up' if lead['now'] > lead['before'] else 'down'} from {hm(lead['before'])} to {hm(lead['now'])}{unit}."
        elif habit and lead and lead["id"] == habit["key"]:
            head = f"{lead['name']} stayed about the same, at {hm(lead['now'])}{unit}."
        elif abs(pull[0] - pull[1]) >= floor:
            head = f"Leisure went {'up' if pull[0] > pull[1] else 'down'} from {hm(pull[1])} to {hm(pull[0])}{unit}."
        else:
            head = "Leisure stayed about the same."
        parts = []
        dr = sum(r["cats"][c]["now"] - r["cats"][c]["before"] for c in ("learning", "building"))
        if abs(dr) >= floor:
            parts.append(f"Focus time went {'up' if dr > 0 else 'down'} by {hm(dr)}{unit}.")
        dl = r["late"]["now"] - r["late"]["before"]
        if abs(dl) >= floor:
            parts.append(f"Leisure after 11 pm went {'up' if dl > 0 else 'down'} by {hm(dl)}{unit}.")
        if not parts:
            parts.append(f"Total laptop time was {hm(r['total']['now'])}{unit}, compared with {hm(r['total']['before'])}{unit} before.")
        return {"head": head, "body": " ".join(parts)}

    # ---- today ------------------------------------------------------------
    def today(self, now):
        with self.store.lock:
            day = self.store.day(now.date())
            hours = [dict.fromkeys(catalog.CATEGORIES, 0) for _ in range(24)]
            rows = defaultdict(float); meta = {}
            for raw, hs in day.get("items", {}).items():
                rid, name, kind, cat = self.info(raw)
                meta[rid] = (name, kind, cat)
                for h, v in hs.items():
                    hours[int(h)][cat] += v
                    rows[rid] += v
            items = [{"id": k, "name": meta[k][0], "type": meta[k][1], "cat": meta[k][2], "now": round(v)} for k, v in rows.items() if v >= 5]
            items.sort(key=lambda i: -i["now"])
            cats = {c: round(sum(h[c] for h in hours)) for c in catalog.CATEGORIES}
            return {"date": now.date().isoformat(), "hour": now.hour, "total": sum(cats.values()), "cats": cats, "items": items,
                    "hours": [{c: round(v) for c, v in h.items()} for h in hours], "rating": day.get("rating"), "pauses": self.pauses([(now.date(), day)])}

    # ---- habits -------------------------------------------------------------
    def habit_seconds(self, h, days):
        """Time on the habit that you did NOT mark as learning."""
        t = 0
        for _, day in days:
            hours = day.get("items", {}).get(h["key"], {})
            t += sum(v for hr, v in hours.items() if h["when"] != "night" or int(hr) in NIGHT)
        return round(t)

    def baseline(self, key, when, today):
        """Your normal week: average of up to the last 28 finished days."""
        first = self.store.first_day() or today
        days = [x for x in self.store.range(max(first, today - 28 * D), today - D)] if first < today else []
        n = self.tracked(days)
        return round(self.habit_seconds({"key": key, "when": when}, days) / n * 7) if n else 0

    def habit_view(self, h, today):
        start = date.fromisoformat(h["start"])
        first = self.store.first_day() or today
        weeks, monday = [], start - timedelta(days=start.weekday()) - timedelta(weeks=4)
        end = date.fromisoformat(h["ended"]) if h.get("ended") else today
        while monday <= end:
            days = self.store.range(monday, min(monday + 6 * D, today))
            if monday + 6 * D >= first and self.tracked(days):
                full = monday + 6 * D < today and self.tracked(days) >= 5
                weeks.append({"from": monday.isoformat(), "sec": self.habit_seconds(h, days), "full": full, "after": monday >= start})
            monday += timedelta(weeks=1)
        this = today - timedelta(days=today.weekday())
        full = [w for w in weeks if w["full"] and w["after"]]
        review = full[-1] if full and h["status"] == "active" and h.get("reviewed") != full[-1]["from"] else None
        name, kind, _ = catalog.describe(h["key"], self.store.settings["names"])
        return {**h, "name": name, "type": kind, "weeks": weeks[-26:], "review": review, "weekSec": self.habit_seconds(h, self.store.range(max(this, start), today)) if h["status"] == "active" else None,
                "latest": full[-1]["sec"] if full else None}

    def habits(self, today):
        with self.store.lock:
            return [self.habit_view(h, today) for h in self.store.settings["habits"]]

    def habits_between(self, s, e, today, shown):
        return [{**self.habit_view(h, today), "pauses": self.pauses(shown, h)} for h in self.store.settings["habits"]
                if date.fromisoformat(h["start"]) <= e and date.fromisoformat(h.get("ended") or today.isoformat()) >= s]

    def suggestions(self, today):
        """Up to 3 habits worth changing, each with the reason in numbers."""
        with self.store.lock:
            first = self.store.first_day()
            if not first or first >= today:
                return []
            recent = self.store.range(max(first, today - 14 * D), today - D)
            older = self.store.range(max(first, today - 28 * D), today - 15 * D) if first <= today - 21 * D else []
            n, m, found = max(1, self.tracked(recent)), max(1, self.tracked(older)), []
            for key in {raw.partition("#")[0] for _, d in recent for raw in d.get("items", {})}:
                _, name, kind, cat = self.info(key)
                if cat not in PULL:
                    continue
                hours = defaultdict(float)
                for _, d in recent:
                    for h, v in d.get("items", {}).get(key, {}).items():
                        hours[int(h)] += v
                week = sum(hours.values()) / n * 7
                late = sum(v for h, v in hours.items() if h in NIGHT) / n * 7
                old = sum(sum(d.get("items", {}).get(key, {}).values()) for _, d in older) / m * 7 if older else None
                if week < 1800:
                    continue
                why = [f"{hm(week)} a week"]
                if late > week * .3:
                    why.append(f"{hm(late)} of it after 11 pm")
                if old and week > old * 1.2 and week - old > 1200:
                    why.append(f"up from {hm(old)}")
                found.append({"key": key, "name": name, "type": kind, "week": round(week), "late": round(late), "why": ", ".join(why),
                              "when": "night" if late > week * .6 else "always", "score": week + late * .5 + max(0, week - (old or week))})
            return sorted(found, key=lambda x: -x["score"])[:3]
