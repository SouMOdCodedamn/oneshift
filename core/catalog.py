"""What we already know about common websites, cloud apps and software.

Everything has a TYPE  : site (website), cloud (software you use in the browser), app (installed software)
and a CATEGORY         : learning, building, social, entertainment, other
The user can change any category in the dashboard; this file is only the starting guess.
"""
import re

CATEGORIES = ["learning", "building", "social", "entertainment", "other"]
PULL = ("social", "entertainment")          # the two that usually pull you away

L, B, S, E, O = CATEGORIES

CLOUD = {  # software that lives in the browser
    "docs.google.com": ("Google Docs, Sheets, Slides", B), "drive.google.com": ("Google Drive", B),
    "mail.google.com": ("Gmail", O), "calendar.google.com": ("Google Calendar", O),
    "meet.google.com": ("Google Meet", O), "colab.research.google.com": ("Google Colab", B),
    "gemini.google.com": ("Gemini", B), "classroom.google.com": ("Google Classroom", L),
    "keep.google.com": ("Google Keep", O), "notebooklm.google.com": ("NotebookLM", L),
    "console.cloud.google.com": ("Google Cloud", B), "console.firebase.google.com": ("Firebase", B),
    "script.google.com": ("Apps Script", B), "photos.google.com": ("Google Photos", O),
    "outlook.live.com": ("Outlook", O), "outlook.office.com": ("Outlook", O), "teams.microsoft.com": ("Teams", O),
    "onedrive.live.com": ("OneDrive", B), "portal.azure.com": ("Azure", B), "console.aws.amazon.com": ("AWS", B),
    "github.com": ("GitHub", B), "gitlab.com": ("GitLab", B), "figma.com": ("Figma", B), "canva.com": ("Canva", B),
    "notion.so": ("Notion", B), "notion.com": ("Notion", B), "claude.ai": ("Claude", B), "chatgpt.com": ("ChatGPT", B),
    "perplexity.ai": ("Perplexity", L), "supabase.com": ("Supabase", B), "render.com": ("Render", B),
    "vercel.com": ("Vercel", B), "netlify.com": ("Netlify", B), "replit.com": ("Replit", B),
    "trello.com": ("Trello", B), "slack.com": ("Slack", O), "zoom.us": ("Zoom", O), "miro.com": ("Miro", B),
    "overleaf.com": ("Overleaf", B), "airtable.com": ("Airtable", B), "linear.app": ("Linear", B),
    "elevenlabs.io": ("ElevenLabs", B), "capcut.com": ("CapCut", B), "postman.co": ("Postman", B),
    "codepen.io": ("CodePen", B), "office.com": ("Microsoft 365", B), "adobe.com": ("Adobe", B),
    "dropbox.com": ("Dropbox", O), "clickup.com": ("ClickUp", B), "localhost": ("Your local projects", B),
}
SITES = {
    "youtube.com": ("YouTube", E), "netflix.com": ("Netflix", E), "hotstar.com": ("JioHotstar", E),
    "primevideo.com": ("Prime Video", E), "music.youtube.com": ("YouTube Music", E), "spotify.com": ("Spotify", E),
    "twitch.tv": ("Twitch", E), "cricbuzz.com": ("Cricbuzz", E), "espncricinfo.com": ("ESPNcricinfo", E),
    "chess.com": ("Chess.com", E), "lichess.org": ("Lichess", E), "9gag.com": ("9GAG", E),
    "instagram.com": ("Instagram", S), "facebook.com": ("Facebook", S), "x.com": ("X", S), "twitter.com": ("X", S),
    "reddit.com": ("Reddit", S), "snapchat.com": ("Snapchat", S), "threads.net": ("Threads", S), "threads.com": ("Threads", S),
    "pinterest.com": ("Pinterest", S), "whatsapp.com": ("WhatsApp Web", S), "telegram.org": ("Telegram Web", S),
    "discord.com": ("Discord", S), "linkedin.com": ("LinkedIn", S), "quora.com": ("Quora", S),
    "geeksforgeeks.org": ("GeeksforGeeks", L), "leetcode.com": ("LeetCode", L), "hackerrank.com": ("HackerRank", L),
    "tryhackme.com": ("TryHackMe", L), "hackthebox.com": ("Hack The Box", L), "portswigger.net": ("PortSwigger", L),
    "nptel.ac.in": ("NPTEL", L), "swayam.gov.in": ("SWAYAM", L), "coursera.org": ("Coursera", L), "udemy.com": ("Udemy", L),
    "edx.org": ("edX", L), "khanacademy.org": ("Khan Academy", L), "wikipedia.org": ("Wikipedia", L),
    "w3schools.com": ("W3Schools", L), "developer.mozilla.org": ("MDN", L), "medium.com": ("Medium", L),
    "arxiv.org": ("arXiv", L), "freecodecamp.org": ("freeCodeCamp", L), "javatpoint.com": ("Javatpoint", L),
    "stackoverflow.com": ("Stack Overflow", B), "npmjs.com": ("npm", B), "pypi.org": ("PyPI", B),
    "huggingface.co": ("Hugging Face", B), "kaggle.com": ("Kaggle", L),
    "google.com": ("Google Search", O), "bing.com": ("Bing", O), "duckduckgo.com": ("DuckDuckGo", O),
    "amazon.in": ("Amazon", O), "amazon.com": ("Amazon", O), "flipkart.com": ("Flipkart", O), "myntra.com": ("Myntra", O),
    "unstop.com": ("Unstop", O), "internshala.com": ("Internshala", O), "naukri.com": ("Naukri", O),
}
APPS = {
    "code.exe": ("VS Code", B), "cursor.exe": ("Cursor", B), "devenv.exe": ("Visual Studio", B),
    "studio64.exe": ("Android Studio", B), "idea64.exe": ("IntelliJ IDEA", B), "pycharm64.exe": ("PyCharm", B),
    "windowsterminal.exe": ("Terminal", B), "powershell.exe": ("PowerShell", B), "cmd.exe": ("Command Prompt", B),
    "wsl.exe": ("WSL", B), "notepad++.exe": ("Notepad++", B), "postman.exe": ("Postman", B), "figma.exe": ("Figma (software)", B),
    "claude.exe": ("Claude (software)", B), "chatgpt.exe": ("ChatGPT (software)", B), "githubdesktop.exe": ("GitHub Desktop", B),
    "docker desktop.exe": ("Docker", B), "winword.exe": ("Word", B), "excel.exe": ("Excel", B), "powerpnt.exe": ("PowerPoint", B),
    "photoshop.exe": ("Photoshop", B), "illustrator.exe": ("Illustrator", B), "adobe premiere pro.exe": ("Premiere Pro", B),
    "afterfx.exe": ("After Effects", B), "resolve.exe": ("DaVinci Resolve", B), "capcut.exe": ("CapCut (software)", B),
    "blender.exe": ("Blender", B), "obsidian.exe": ("Obsidian", L), "onenote.exe": ("OneNote", L), "notion.exe": ("Notion (software)", B),
    "wireshark.exe": ("Wireshark", L), "virtualbox.exe": ("VirtualBox", L), "virtualboxvm.exe": ("VirtualBox", L),
    "vmware.exe": ("VMware", L), "burpsuitecommunity.exe": ("Burp Suite", L), "acrobat.exe": ("Acrobat", L), "acrord32.exe": ("Acrobat Reader", L),
    "whatsapp.exe": ("WhatsApp", S), "whatsapp.root.exe": ("WhatsApp", S), "telegram.exe": ("Telegram", S), "discord.exe": ("Discord (software)", S),
    "spotify.exe": ("Spotify (software)", E), "vlc.exe": ("VLC", E), "steam.exe": ("Steam", E), "valorant-win64-shipping.exe": ("Valorant", E),
    "netflix.exe": ("Netflix (software)", E), "gta5.exe": ("GTA V", E), "epicgameslauncher.exe": ("Epic Games", E),
    "explorer.exe": ("File Explorer", O), "notepad.exe": ("Notepad", O), "zoom.exe": ("Zoom (software)", O), "ms-teams.exe": ("Teams (software)", O),
    "outlook.exe": ("Outlook (software)", O), "olk.exe": ("Outlook (software)", O), "systemsettings.exe": ("Windows Settings", O), "taskmgr.exe": ("Task Manager", O),
    "chrome.exe": ("Chrome (site not known)", O), "msedge.exe": ("Edge (site not known)", O),
    "brave.exe": ("Brave (site not known)", O), "firefox.exe": ("Firefox (site not known)", O),
}
BROWSERS = {"chrome.exe": "chrome", "msedge.exe": "edge", "brave.exe": "brave"}
IGNORE = {"lockapp.exe", "logonui.exe", "scrnsave.scr", "searchhost.exe", "startmenuexperiencehost.exe", "shellexperiencehost.exe"}
VIDEO_APPS = {"vlc.exe", "netflix.exe", "mpc-hc64.exe", "microsoft.media.player.exe"}  # count these even if the mouse is still

# hosts where the first part of the name matters, so docs.google.com and mail.google.com stay separate
KEEP_SUB = ("google.com", "microsoft.com", "live.com", "office.com", "amazon.com", "youtube.com", "mozilla.org",
            "github.io", "vercel.app", "netlify.app", "web.app", "firebaseapp.com", "onrender.com", "pages.dev", "supabase.co")
TWO_PART = {"co.in", "ac.in", "gov.in", "org.in", "net.in", "nic.in", "edu.in", "res.in", "co.uk", "ac.uk", "org.uk",
            "gov.uk", "com.au", "edu.au", "co.jp", "co.nz", "com.br", "com.sg", "co.za", "com.bd"}
_HOST = re.compile(r"^[a-z0-9]([a-z0-9.-]{0,250}[a-z0-9])?$")
_KEY = re.compile(r"^(site|app):[^\x00-\x1f#<>\"]{1,150}$")


def clean_site(host):
    """www.m.YouTube.com -> youtube.com. Only the site name is ever kept, never the page address."""
    host = (host or "").strip().lower().rstrip(".")
    if not host or not _HOST.match(host):
        return None
    if host == "localhost" or re.match(r"^(127|10|192\.168|172\.(1[6-9]|2\d|3[01]))[\d.]*$", host):
        return "localhost"
    if re.match(r"^[\d.]+$", host):
        return host
    host = re.sub(r"^(www\d?|m|mobile)\.", "", host)
    if host in CLOUD or host in SITES:
        return host
    if host.endswith("console.aws.amazon.com"):
        return "console.aws.amazon.com"
    if any(host == k or host.endswith("." + k) for k in KEEP_SUB):
        return host
    parts = host.split(".")
    n = 3 if ".".join(parts[-2:]) in TWO_PART else 2
    return ".".join(parts[-n:])


def valid_key(key):
    return isinstance(key, str) and bool(_KEY.match(key))


def describe(key, names=None):
    """key -> (name, type, default category)"""
    kind, _, ident = key.partition(":")
    if kind == "app":
        name, cat = APPS.get(ident, (None, O))
        return name or (names or {}).get(key) or ident.removesuffix(".exe").title(), "app", cat
    if ident in CLOUD:
        return CLOUD[ident][0], "cloud", CLOUD[ident][1]
    name, cat = SITES.get(ident, (ident, O))
    return name, "site", cat
