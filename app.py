"""OneShift: see where your laptop time goes, then change one habit at a time.

    python app.py              start (opens the dashboard)
    python app.py --background start without opening the dashboard
    python app.py --demo       open with made-up sample data, in a separate folder
"""
import argparse, json, logging, os, subprocess, sys, threading, time, urllib.error, urllib.request, webbrowser
from datetime import datetime
from pathlib import Path

if sys.version_info < (3, 9):
    sys.exit("OneShift needs Python 3.9 or newer.")

from core.engine import Engine
from core.server import App, VERSION, make_server
from core.store import Store

HERE = Path(__file__).resolve().parent
PORT, STEP = 47821, 5                      # look at the front window every 5 seconds
log = logging.getLogger("oneshift")

try:
    from core import win
except ImportError:
    win = None                             # not Windows: websites still work through the extension, software doesn't


LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def already_running(port):
    """True if this version is running. An older one is asked to close, so an update takes over by itself."""
    base = f"http://127.0.0.1:{port}"
    try:
        with LOCAL.open(base + "/api/ping", timeout=1) as r:
            info = json.load(r)
        if info.get("app") != "OneShift" or info.get("version") == VERSION:
            return info.get("app") == "OneShift"
        LOCAL.open(urllib.request.Request(base + "/api/quit", b"{}", {"Content-Type": "application/json", "Origin": base}), timeout=2).close()
        time.sleep(1.5)
    except urllib.error.HTTPError:
        return True                        # version 1.0 can't be asked to close
    except (OSError, ValueError):
        pass
    return False


def start_command():
    exe = Path(sys.executable)
    quiet = exe.with_name("pythonw.exe")
    return f'"{quiet if quiet.exists() else exe}" "{HERE / "app.py"}" --background'


def show_app_pause(app, key, front):
    """For software: a small window on top asking the same question the browser page asks."""
    info = app.pause_info(key, app.now())
    env = {**os.environ, "ONESHIFT": json.dumps({"port": app.port, "token": app.token, "key": key, "hwnd": front["hwnd"], **info})}
    return subprocess.Popen([sys.executable, str(HERE / "pause_window.py")], env=env)


def watch(app, engine, store, stop):
    last, saved, popup = time.monotonic(), time.monotonic(), None
    while not stop.wait(STEP):
        now_m = time.monotonic()
        gap, last = min(now_m - last, STEP * 2), now_m      # after sleep the gap is hours; never count that
        try:
            now = datetime.now()
            if win:
                front, idle = win.front_window(), win.idle_seconds()
            else:                                           # browser only
                live = [b for b, s in engine.sites.items() if now_m - s["at"] <= 75]
                front, idle = ({"exe": "chrome.exe", "name": None, "hwnd": 0}, 0) if "chrome" in live else (None, 0)
            if front and popup and popup.poll() is None and front.get("pid") == popup.pid:
                front = None                                # our own pause window isn't screen time
            key = engine.tick(now, gap, front, idle)
            if win and key and key.startswith("app:") and engine.should_pause(key, now) and (popup is None or popup.poll() is not None):
                popup = show_app_pause(app, key, front)
            if now_m - saved >= 30:
                store.flush()
                saved = now_m
        except Exception:                                   # one bad moment must not stop the day's count
            log.exception("tick failed")
    store.flush()


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--background", action="store_true")
    a.add_argument("--demo", action="store_true")
    a.add_argument("--data", help="folder for the day files")
    a.add_argument("--port", type=int)
    a = a.parse_args()
    port = a.port or (PORT + 1 if a.demo else PORT)
    url = f"http://127.0.0.1:{port}/"
    if already_running(port):
        if not a.background:
            webbrowser.open(url)
        return
    root = Path(a.data) if a.data else Path.home() / ("OneShift Sample Data" if a.demo else "OneShift Data")
    store = Store(root)
    logging.basicConfig(filename=str(root / "oneshift.log"), level=logging.WARNING, format="%(asctime)s %(message)s")
    if a.demo:
        from core import sample
        now = datetime.now().replace(hour=21, minute=10)    # sample data always shows an evening, with a full day behind it
        sample.fill(store, now)
    engine = Engine(store)
    auto = (lambda on=None: win.autostart(on, start_command())) if win else None
    app = App(store, engine, port, demo=a.demo, now=(lambda: now) if a.demo else datetime.now, autostart=auto, minimise=win.minimise if win else None)
    try:
        server = make_server(app)
    except OSError as e:
        log.error("port %s is taken: %s", port, e)
        sys.exit(f"Port {port} is used by another program. Try: python app.py --port 47900")
    app.quit = lambda: threading.Timer(.3, server.shutdown).start()
    stop = threading.Event()
    if not a.demo:
        threading.Thread(target=watch, args=(app, engine, store, stop), daemon=True).start()
    if not a.background:
        threading.Timer(.5, webbrowser.open, [url]).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop.set()
        store.flush()


if __name__ == "__main__":
    main()
