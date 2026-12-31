"""Checks that need Windows itself. Skipped everywhere else."""
import json, subprocess, sys, tempfile, time, unittest, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))


@unittest.skipUnless(sys.platform == "win32", "Windows only")
class Windows(unittest.TestCase):
    def test_front_window_and_idle_time(self):
        from core import win
        front = win.front_window()                       # may be None on a machine with no open window
        self.assertTrue(front is None or front["exe"].endswith(".exe"), front)
        self.assertGreaterEqual(win.idle_seconds(), 0)

    def test_app_starts_answers_and_closes(self):
        with tempfile.TemporaryDirectory() as folder:
            app = subprocess.Popen([sys.executable, str(ROOT / "app.py"), "--background", "--data", folder, "--port", "47990"], stdin=subprocess.DEVNULL)
            base = "http://127.0.0.1:47990"
            try:
                for _ in range(30):
                    time.sleep(.5)
                    try:
                        info = json.load(LOCAL.open(base + "/api/ping", timeout=2)); break
                    except OSError:
                        pass
                else:
                    self.fail("the app never answered")
                self.assertEqual(info["app"], "OneShift")
                self.assertIn(b"OneShift", LOCAL.open(base + "/", timeout=2).read())
                time.sleep(6)                            # at least one look at the front window
                LOCAL.open(urllib.request.Request(base + "/api/quit", b"{}", {"Content-Type": "application/json", "Origin": base}), timeout=2).read()
                self.assertEqual(app.wait(timeout=15), 0)
                log = Path(folder, "oneshift.log")
                self.assertEqual(log.read_text() if log.exists() else "", "")
            finally:
                if app.poll() is None:
                    app.kill(); app.wait()


if __name__ == "__main__":
    unittest.main()
