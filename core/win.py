"""The only Windows-specific file. Asks Windows two things: which window is in front, and how long you've been idle.
It never reads window titles, keystrokes or screen contents."""
import ctypes, os, sys
from ctypes import wintypes as w

if sys.platform != "win32":
    raise ImportError("Windows only")

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
version = ctypes.WinDLL("version", use_last_error=True)

ENUM = ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
user32.GetForegroundWindow.restype = w.HWND
user32.GetWindowThreadProcessId.argtypes = [w.HWND, ctypes.POINTER(w.DWORD)]
user32.EnumChildWindows.argtypes = [w.HWND, ENUM, w.LPARAM]
user32.ShowWindow.argtypes = [w.HWND, ctypes.c_int]
kernel32.OpenProcess.restype = w.HANDLE
kernel32.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
kernel32.CloseHandle.argtypes = [w.HANDLE]
kernel32.GetTickCount.restype = w.DWORD
kernel32.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]
version.GetFileVersionInfoSizeW.argtypes = [w.LPCWSTR, ctypes.POINTER(w.DWORD)]
version.GetFileVersionInfoW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, ctypes.c_void_p]
version.VerQueryValueW.argtypes = [ctypes.c_void_p, w.LPCWSTR, ctypes.POINTER(ctypes.c_void_p), ctypes.POINTER(w.UINT)]


class LASTINPUTINFO(ctypes.Structure):
    _fields_ = [("cbSize", w.UINT), ("dwTime", w.DWORD)]


def idle_seconds():
    info = LASTINPUTINFO(ctypes.sizeof(LASTINPUTINFO))
    if not user32.GetLastInputInfo(ctypes.byref(info)):
        return 0
    return ((kernel32.GetTickCount() - info.dwTime) & 0xFFFFFFFF) / 1000


def _pid(hwnd):
    pid = w.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return pid.value


def _path(pid):
    h = kernel32.OpenProcess(0x1000, False, pid)       # "limited information" only
    if not h:
        return None
    try:
        size = w.DWORD(1024)
        buf = ctypes.create_unicode_buffer(size.value)
        return buf.value if kernel32.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size)) else None
    finally:
        kernel32.CloseHandle(h)


_names = {}


def friendly_name(path):
    """The name the software gives itself, e.g. 'Visual Studio Code'."""
    if path in _names:
        return _names[path]
    name = None
    try:
        size = version.GetFileVersionInfoSizeW(path, None)
        if size:
            data = ctypes.create_string_buffer(size)
            ptr, n = ctypes.c_void_p(), w.UINT()
            if version.GetFileVersionInfoW(path, 0, size, data) and \
               version.VerQueryValueW(data, "\\VarFileInfo\\Translation", ctypes.byref(ptr), ctypes.byref(n)) and n.value >= 4:
                lang, page = ctypes.cast(ptr, ctypes.POINTER(w.WORD * 2)).contents
                if version.VerQueryValueW(data, f"\\StringFileInfo\\{lang:04x}{page:04x}\\FileDescription", ctypes.byref(ptr), ctypes.byref(n)) and n.value:
                    name = ctypes.wstring_at(ptr.value).strip()[:60]
    except OSError:
        pass
    _names[path] = name or None
    return _names[path]


def front_window():
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return None
    pid = _pid(hwnd)
    path = _path(pid)
    if path and os.path.basename(path).lower() == "applicationframehost.exe":   # Store apps hide inside this one
        found = []

        @ENUM
        def look(child, _):
            p = _pid(child)
            if p and p != pid:
                found.append(p)
                return False
            return True
        user32.EnumChildWindows(hwnd, look, 0)
        path = _path(found[0]) if found else None
    if not path:
        return None
    return {"exe": os.path.basename(path).lower(), "name": friendly_name(path), "hwnd": int(hwnd), "pid": pid}


def minimise(hwnd):
    user32.ShowWindow(hwnd, 6)


RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"


def autostart(on=None, command=None):
    """Read or change 'start with Windows' (for your user only)."""
    import winreg
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN, 0, winreg.KEY_READ | winreg.KEY_WRITE) as k:
        if on is True:
            winreg.SetValueEx(k, "OneShift", 0, winreg.REG_SZ, command)
        elif on is False:
            try:
                winreg.DeleteValue(k, "OneShift")
            except FileNotFoundError:
                pass
        try:
            return bool(winreg.QueryValueEx(k, "OneShift")[0])
        except FileNotFoundError:
            return False
