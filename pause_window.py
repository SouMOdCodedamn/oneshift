"""The pause for installed software: a small window on top. Started by app.py, closes itself after you choose."""
import json, os, tkinter as tk, urllib.request

info = json.loads(os.environ["ONESHIFT"])
BG, INK, SOFT, LINE = "#19201F", "#EDF2F1", "#9FADAA", "#2B3533"


def hm(s):
    m = round(s / 60)
    return f"{m}m" if m < 60 else f"{m // 60}h" + (f" {m % 60}m" if m % 60 else "")


def choose(choice):
    body = json.dumps({"key": info["key"], "choice": choice, "hwnd": info["hwnd"]}).encode()
    req = urllib.request.Request(f"http://127.0.0.1:{info['port']}/api/ext/choice", body,
                                 {"Content-Type": "application/json", "X-OneShift": info["token"]})
    try:
        urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=3).read()
    except OSError:
        pass
    root.destroy()


root = tk.Tk()
root.title("OneShift")
root.configure(bg=BG, padx=40, pady=36)
root.attributes("-topmost", True)
root.resizable(False, False)
tk.Label(root, text=f"Why {info['name']}?", font=("Segoe UI Semibold", 28), bg=BG, fg=INK).pack(anchor="w")
tk.Label(root, text=info["plan"], font=("Segoe UI", 14), bg=BG, fg=INK, wraplength=460, justify="left").pack(anchor="w", pady=(10, 26))
row = tk.Frame(root, bg=BG)
row.pack(anchor="w")
style = dict(font=("Segoe UI", 11), relief="flat", padx=14, pady=8, cursor="hand2", bd=0)
go = tk.Button(row, text="Close it", bg=INK, fg=BG, activebackground=SOFT, command=lambda: choose("leave"), **style)
go.pack(side="left", padx=(0, 8))
later = [tk.Button(row, text=t, bg=LINE, fg=INK, activebackground=SOFT, disabledforeground="#6C7A77", state="disabled", command=lambda c=c: choose(c), **style)
         for t, c in (("Learning, 45 min", "learning"), ("A break, 10 min", "break"))]
for b in later:
    b.pack(side="left", padx=(0, 8))
tk.Label(root, text=f"{hm(info['today'])} today. {hm(info['week'] or 0)} of {hm(info['target'])} this week.", font=("Segoe UI", 10), bg=BG, fg=SOFT).pack(anchor="w", pady=(24, 0))
root.after(8000, lambda: [b.config(state="normal") for b in later])
root.protocol("WM_DELETE_WINDOW", lambda: choose("break"))
root.update_idletasks()
root.geometry(f"+{(root.winfo_screenwidth() - root.winfo_width()) // 2}+{(root.winfo_screenheight() - root.winfo_height()) // 3}")
go.focus_force()
root.mainloop()
