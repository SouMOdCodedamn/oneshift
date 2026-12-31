# OneShift

See where your laptop time goes, then change one habit at a time.

**[Try the live demo](https://soumodcodedamn.github.io/oneshift/)** (sample data, nothing to install)

![The Today screen: one number, a focus and leisure split, and one habit](docs/today.png)

A dashboard alone rarely changes a habit. OneShift counts your software, websites and cloud apps, helps you pick **one** habit, and asks "why?" at the moment you open it. Weekly, monthly and 3-month reports show whether it worked.

- **Private by design.** No account, no server, no database. Everything stays on your laptop, and only names and durations are saved.
- **Fair comparisons.** An unfinished week is never compared with a full one.
- **No dependencies.** Python's standard library, plain JavaScript, and a small Chrome extension.

![The 3-month report: a plain sentence, a chart, and three numbers](docs/report.png)

## Start it (Windows, about 5 minutes)

1. Install Python 3.9 or newer from https://www.python.org/downloads/. If the installer shows **Add python.exe to PATH**, tick it. Skip this step if you already have it.
2. On this page, click **Code**, then **Download ZIP**. Unzip it somewhere permanent, like `Documents\OneShift`.
3. Double-click **OneShift.bat**. The dashboard opens at http://127.0.0.1:47821
4. Connect Chrome: open `chrome://extensions`, turn on **Developer mode** (top right), click **Load unpacked** and choose the `extension` folder.
   Edge and Brave work the same way.
5. In **Settings**, click **Start with Windows**.

Double-click **See sample report.bat** to see full reports with made-up data. It uses its own folder.

## Updating from an older version

Replace the files in your OneShift folder with the new ones. Your numbers are kept, because they live in a separate folder.
Then restart your laptop once, open `chrome://extensions` and click the reload arrow on OneShift.

## The screens

- **Today**: one number, one habit. The "well spent?" question appears only after 6 pm.
- **Reports**: one sentence, then Overview, Habit, Hours, and Apps and sites, one at a time.
- **Habit**: the one you're working on.
- Only two colours carry meaning. Green is focus (learning and building), orange is leisure (social and entertainment). It follows your Windows light or dark mode.

## How it changes a habit

1. **Week 1: watch.** It only counts, so you know your real number.
2. **Pick one habit.** It suggests up to three from your own data. You set a weekly target and write what you'll do instead.
3. **The pause.** When you open that site or software, it asks why, shows your sentence, and makes you wait 8 seconds.
   Close it, go on for learning (45 min), or take a break (10 min). It never blocks you.
4. **The weekly review.** Under target: keep it, lower it, or move to the next habit. Over target: raise the target or carry on.
5. **Reports.** Week, month and 3 months, each compared with the one before.

## How the comparison stays fair

- An unfinished period is compared with the same number of days of the earlier one. Today is left out until it's over.
- Month and 3-month reports use time per day, because months have different lengths.
- If the earlier period has too few recorded days, you see no comparison instead of a wrong one.

## What is saved

The name of the software or site, and seconds per hour. Example from one day file:

    {"items": {"site:youtube.com": {"21": 1800, "22": 640}, "app:code.exe": {"18": 2900}}}

Never saved: page addresses, page or window titles, what you type, screenshots, incognito tabs.
The files are in `OneShift Data` in your user folder. To back up, copy that folder. To remove everything, use Settings.

Chrome warns that the extension can "read your browsing history". It needs that permission to see which site is in front.
It sends the site name only to 127.0.0.1, which is your own laptop. The code is in `extension/background.js`, about 60 lines.

## Security

The dashboard is a small web server on your own laptop, so it's built to refuse everyone else:

- It listens on `127.0.0.1` only, so other devices on your network can't reach it.
- It checks the `Host` header, which stops a website from reaching it through DNS rebinding.
- It checks the `Origin` of every change, so a page you visit can't send it commands. Only the dashboard and this one extension can.
- CSV exports can't run formulas in Excel.
- Names are added to the page as text, never as HTML, and a Content Security Policy is set.

The first four are covered by `tests/test_oneshift.py`.

## Limits

- It only counts while it's running, and it can't see time from before you installed it.
- Websites are counted by name only in browsers that have the extension. In others you just see the browser's name.
- After 3 minutes without mouse or keyboard it stops counting, unless the tab in front is playing sound.
- Windows only for software. On Mac and Linux it counts Chrome websites only.

## The code

| File | What it does |
|---|---|
| `app.py` | Starts everything, looks at the front window every 5 seconds |
| `core/win.py` | The only Windows-specific part |
| `core/engine.py` | Decides what each moment counts as, and when to ask |
| `core/store.py` | One JSON file per day |
| `core/reports.py` | The report maths and the headline sentence |
| `core/server.py` | Local dashboard server and its security checks |
| `core/catalog.py` | Known sites and software, and their starting category |
| `extension/` | Chrome extension and the pause page |
| `web/` | The dashboard |
| `tools/build_demo.py` | Builds `docs/`, the live demo |

Run the tests: `python -m unittest discover tests`. GitHub also runs them on Windows after every push.

The font is [Geist](https://github.com/vercel/geist-font), under the SIL Open Font License.
