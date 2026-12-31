"""No database: one small JSON file per day, plus settings.json, in a folder you can open and read."""
import json, os, shutil, threading
from datetime import date, timedelta
from pathlib import Path

DEFAULTS = {"categories": {}, "names": {}, "habits": [], "tracking": True, "goal_days": 7}


class Store:
    def __init__(self, root):
        self.root = Path(root)
        self.days = self.root / "days"
        self.days.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.cache, self.dirty = {}, set()
        self.settings = {**json.loads(json.dumps(DEFAULTS)), **(self._read(self.root / "settings.json") or {})}

    @staticmethod
    def _read(path):
        try:
            return json.loads(path.read_text("utf-8"))
        except FileNotFoundError:
            return None
        except (ValueError, OSError):          # damaged file: set it aside, never crash or silently overwrite it
            try:
                path.replace(path.with_suffix(".damaged"))
            except OSError:
                pass
            return None

    @staticmethod
    def _write(path, data):
        tmp = path.with_suffix(".tmp")         # write beside, then swap, so a power cut can't leave half a file
        tmp.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), "utf-8")
        os.replace(tmp, path)

    def day(self, d):
        d = d.isoformat() if isinstance(d, date) else d
        with self.lock:
            if d not in self.cache:
                self.cache[d] = self._read(self.days / f"{d}.json") or {}
            return self.cache[d]

    def edit_day(self, d):
        d = d.isoformat() if isinstance(d, date) else d
        self.dirty.add(d)
        return self.day(d)

    def add(self, now, key, seconds):
        """items = { "site:youtube.com": { "22": 1800 } }  -> seconds per hour of the day"""
        with self.lock:
            hours = self.edit_day(now.date()).setdefault("items", {}).setdefault(key, {})
            h = str(now.hour)
            hours[h] = round(hours.get(h, 0) + seconds, 1)

    def flush(self):
        with self.lock:
            for d in list(self.dirty):
                self._write(self.days / f"{d}.json", self.cache[d])
                self.dirty.discard(d)

    def save_settings(self):
        with self.lock:
            self._write(self.root / "settings.json", self.settings)

    def first_day(self):
        with self.lock:
            names = [p.stem for p in self.days.glob("????-??-??.json")] + [d for d in self.dirty]
        return date.fromisoformat(min(names)) if names else None

    def range(self, start, end):
        out = []
        while start <= end:
            out.append((start, self.day(start)))
            start += timedelta(days=1)
        return out

    def wipe(self):
        with self.lock:
            shutil.rmtree(self.days, ignore_errors=True)
            self.days.mkdir(parents=True, exist_ok=True)
            self.cache, self.dirty = {}, set()
            self.settings = {**json.loads(json.dumps(DEFAULTS)), "names": {}}
            self.save_settings()
