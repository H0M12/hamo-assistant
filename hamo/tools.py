"""PC control tools for Hamo.

Every capability the assistant can actually perform lives here. The LLM picks a
tool by name and passes JSON arguments; `run()` executes it and returns a short
text result that goes back to the model (or straight to the user when the app
runs without a model).
"""
from __future__ import annotations

import ctypes
import datetime as dt
import glob
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

IS_WIN = os.name == "nt"
HOME = Path.home()
NOTES_DIR = HOME / "Hamo"
NOTES_FILE = NOTES_DIR / "notes.md"
MEMORY_FILE = NOTES_DIR / "memory.md"
SHOTS_DIR = HOME / "Pictures" / "Hamo"

# --------------------------------------------------------------------------
# Windows input helpers
# --------------------------------------------------------------------------
_VK = {
    "backspace": 0x08, "tab": 0x09, "enter": 0x0D, "escape": 0x1B, "space": 0x20,
    "left": 0x25, "up": 0x26, "right": 0x27, "down": 0x28,
    "alt": 0x12, "ctrl": 0x11, "shift": 0x10, "win": 0x5B,
    "f1": 0x70, "f2": 0x71, "f3": 0x72, "f4": 0x73, "f5": 0x74, "f6": 0x75,
    "f7": 0x76, "f8": 0x77, "f9": 0x78, "f10": 0x79, "f11": 0x7A, "f12": 0x7B,
    "play_pause": 0xB3, "next_track": 0xB0, "prev_track": 0xB1, "stop": 0xB2,
    "volume_mute": 0xAD, "volume_down": 0xAE, "volume_up": 0xAF,
    "home": 0x24, "end": 0x23, "delete": 0x2E, "insert": 0x2D,
    "pageup": 0x21, "pagedown": 0x22,
}
for _c in "abcdefghijklmnopqrstuvwxyz0123456789":
    _VK[_c] = ord(_c.upper())


def _key_down(vk: int) -> None:
    if IS_WIN:
        ctypes.windll.user32.keybd_event(vk, 0, 0, 0)


def _key_up(vk: int) -> None:
    if IS_WIN:
        ctypes.windll.user32.keybd_event(vk, 0, 2, 0)


def _tap(vk: int, times: int = 1, gap: float = 0.03) -> None:
    for _ in range(times):
        _key_down(vk)
        time.sleep(gap)
        _key_up(vk)
        time.sleep(gap)


def _combo(keys: list[int]) -> None:
    for vk in keys:
        _key_down(vk)
        time.sleep(0.02)
    for vk in reversed(keys):
        _key_up(vk)
        time.sleep(0.02)


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", ctypes.c_ushort),
        ("wScan", ctypes.c_ushort),
        ("dwFlags", ctypes.c_ulong),
        ("time", ctypes.c_ulong),
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
    ]


class _INPUT(ctypes.Structure):
    _fields_ = [("type", ctypes.c_ulong), ("ki", _KEYBDINPUT),
                ("pad", ctypes.c_ubyte * 8)]


def _type_unicode(text: str) -> None:
    """Type arbitrary unicode text into the focused window (Windows)."""
    if not IS_WIN:
        return
    for char in text:
        code = ord(char)
        for flag in (0x0004, 0x0004 | 0x0002):  # key down, then key up
            inp = _INPUT(type=1, ki=_KEYBDINPUT(wVk=0, wScan=code, dwFlags=flag,
                                                time=0, dwExtraInfo=None))
            ctypes.windll.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(_INPUT))
            time.sleep(0.001)


# --------------------------------------------------------------------------
# App launching
# --------------------------------------------------------------------------
_APPS = {
    "notepad": "notepad.exe", "نوتباد": "notepad.exe", "المفكرة": "notepad.exe",
    "calculator": "calc.exe", "calc": "calc.exe", "الحاسبة": "calc.exe", "الالة الحاسبة": "calc.exe",
    "chrome": "chrome", "كروم": "chrome", "google chrome": "chrome",
    "edge": "msedge", "ايدج": "msedge", "مايكروسوفت ايدج": "msedge",
    "firefox": "firefox", "فايرفوكس": "firefox",
    "code": "code", "vscode": "code", "vs code": "code", "في اس كود": "code",
    "word": "winword", "وورد": "winword",
    "excel": "excel", "اكسل": "excel", "اكسيل": "excel",
    "powerpoint": "powerpnt", "بوربوينت": "powerpnt",
    "explorer": "explorer", "files": "explorer", "الملفات": "explorer", "ماي كمبيوتر": "explorer",
    "settings": "ms-settings:", "الاعدادات": "ms-settings:", "اعدادات": "ms-settings:",
    "store": "ms-windows-store:", "الستور": "ms-windows-store:", "المتجر": "ms-windows-store:",
    "task manager": "taskmgr", "تاسك مانجر": "taskmgr", "مدير المهام": "taskmgr",
    "terminal": "wt", "التيرمنال": "wt", "powershell": "powershell",
    "cmd": "cmd", "command prompt": "cmd",
    "spotify": "spotify", "سبوتيفاي": "spotify",
    "whatsapp": "whatsapp:", "واتساب": "whatsapp:", "واتس": "whatsapp:",
    "telegram": "telegram", "تليجرام": "telegram",
    "discord": "discord", "ديسكورد": "discord",
    "steam": "steam", "ستيم": "steam",
    "camera": "microsoft.windows.camera:", "الكاميرا": "microsoft.windows.camera:",
    "paint": "mspaint", "الرسام": "mspaint", "paint3d": "ms-paint:",
    "calendar": "outlookcal:", "التقويم": "outlookcal:",
    "mail": "outlookmail:", "الايميل": "outlookmail:",
}


def _start_menu_shortcuts() -> list[Path]:
    roots = []
    if not IS_WIN:
        return roots
    for env in ("ProgramData", "APPDATA"):
        base = os.environ.get(env)
        if base:
            roots.append(Path(base) / "Microsoft" / "Windows" / "Start Menu" / "Programs")
    out: list[Path] = []
    for root in roots:
        try:
            out.extend(root.rglob("*.lnk"))
        except Exception:
            continue
    return out


def _normalise(name: str) -> str:
    text = (name or "").strip().lower()
    text = text.replace("ال", "ال")
    for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ى", "ي"), ("ة", "ه")):
        text = text.replace(a, b)
    return re.sub(r"\s+", " ", text)


def _launch(target: str) -> bool:
    try:
        if IS_WIN:
            os.startfile(target)  # type: ignore[attr-defined]
        else:
            subprocess.Popen(["xdg-open", target], stdout=subprocess.DEVNULL,
                             stderr=subprocess.DEVNULL)
        return True
    except Exception:
        return False


def _open_app(name: str) -> str:
    key = _normalise(name)
    target = _APPS.get(key)
    if target:
        if _launch(target):
            return f"فتحت {name}."
    exe = shutil.which(key.split()[0]) if key else None
    if exe and _launch(exe):
        return f"فتحت {name}."
    for shortcut in _start_menu_shortcuts():
        if key and key in _normalise(shortcut.stem):
            if _launch(str(shortcut)):
                return f"فتحت {shortcut.stem}."
    if _launch(name):
        return f"جربت أفتح {name}."
    return f"معرفتش ألاقي برنامج اسمه {name} على الجهاز."


# --------------------------------------------------------------------------
# Tool registry
# --------------------------------------------------------------------------
HANDLERS: dict = {}
SCHEMAS: list = []


def tool(name: str, description: str, parameters: dict):
    def deco(fn):
        HANDLERS[name] = fn
        SCHEMAS.append({
            "type": "function",
            "function": {"name": name, "description": description,
                         "parameters": {"type": "object", "properties": parameters,
                                        "required": [k for k, v in parameters.items()
                                                     if v.get("required")]}},
        })
        return fn
    return deco


def _p(desc: str, typ: str = "string", required: bool = True, **extra) -> dict:
    out = {"type": typ, "description": desc}
    if required:
        out["required"] = True
    out.update(extra)
    return out


@tool("open_app", "افتح برنامج او تطبيق على الويندوز بالاسم.", {"name": _p("اسم البرنامج")})
def t_open_app(name: str = "") -> str:
    return _open_app(name)


@tool("open_url", "افتح رابط موقع في المتصفح.", {"url": _p("الرابط الكامل")})
def t_open_url(url: str = "") -> str:
    url = url.strip()
    if not url:
        return "مفيش رابط."
    if not re.match(r"^[a-zA-Z][\w+.-]*://", url):
        url = "https://" + url
    return "فتحت الرابط." if _launch(url) else "معرفتش أفتح الرابط."


@tool("web_search", "ابحث في جوجل وافتح النتيجة في المتصفح.",
      {"query": _p("كلمة البحث")})
def t_web_search(query: str = "") -> str:
    import urllib.parse
    url = "https://www.google.com/search?q=" + urllib.parse.quote(query)
    return "دورت على " + query if _launch(url) else "معرفتش أفتح البحث."


@tool("set_volume", "اظبط مستوى صوت الجهاز من 0 لـ 100.",
      {"level": _p("النسبة المطلوبة", "integer")})
def t_set_volume(level: int = 50) -> str:
    level = max(0, min(100, int(level)))
    try:
        from ctypes import POINTER, cast
        from comtypes import CLSCTX_ALL
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
        devices = AudioUtilities.GetSpeakers()
        interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
        volume = cast(interface, POINTER(IAudioEndpointVolume))
        volume.SetMasterVolumeLevelScalar(level / 100.0, None)
        return f"الصوت بقى {level}%."
    except Exception:
        for _ in range(level // 2):
            _tap(_VK["volume_up"], 1, 0.01)
        return f"جربت أظبط الصوت على {level}%."


@tool("change_volume", "علي الصوت او وطيه.",
      {"direction": _p("up او down"), "steps": _p("عدد الخطوات", "integer", False)})
def t_change_volume(direction: str = "up", steps: int = 5) -> str:
    key = _VK["volume_up"] if str(direction).lower() in ("up", "علي", "اعلي") else _VK["volume_down"]
    _tap(key, max(1, min(20, int(steps))), 0.01)
    return "عليت الصوت." if key == _VK["volume_up"] else "وطيت الصوت."


@tool("mute", "اكتم الصوت او شغله تاني.", {})
def t_mute() -> str:
    _tap(_VK["volume_mute"])
    return "كتمت الصوت."


@tool("media", "تحكم في تشغيل الميديا (play_pause, next, prev, stop).",
      {"action": _p("play_pause او next او prev او stop")})
def t_media(action: str = "play_pause") -> str:
    key = {"play_pause": "play_pause", "next": "next_track", "prev": "prev_track",
           "stop": "stop"}.get(str(action).lower(), "play_pause")
    _tap(_VK[key])
    return f"نفذت {action}."


@tool("screenshot", "خد لقطة شاشة واحفظها في مجلد الصور.", {})
def t_screenshot() -> str:
    SHOTS_DIR.mkdir(parents=True, exist_ok=True)
    path = SHOTS_DIR / ("shot_" + dt.datetime.now().strftime("%Y%m%d_%H%M%S") + ".png")
    try:
        from PIL import ImageGrab
        ImageGrab.grab(all_screens=True).save(path)
        return f"حفظت لقطة الشاشة في {path}."
    except Exception as exc:
        return f"مقدرتش آخد لقطة شاشة ({exc})."


@tool("type_text", "اكتب نص في المكان اللي المؤشر فيه دلوقتي.",
      {"text": _p("النص المطلوب كتابته")})
def t_type_text(text: str = "") -> str:
    _type_unicode(text)
    return "كتبت النص."


@tool("press_keys", "اضغط اختصارات كيبورد زي ctrl+c او alt+tab.",
      {"keys": _p("الاختصار مفصول بـ + زي ctrl+shift+esc")})
def t_press_keys(keys: str = "") -> str:
    parts = [k.strip().lower() for k in str(keys).split("+") if k.strip()]
    codes = [_VK.get(p) for p in parts]
    if not parts or any(c is None for c in codes):
        return "الاختصار ده مش معروف عندي."
    _combo(codes)  # type: ignore[arg-type]
    return f"ضغطت {keys}."


@tool("window", "تحكم في الشبابيك (show_desktop, switch, close_active, snap_left, snap_right, maximize).",
      {"action": _p("اسم الحركة")})
def t_window(action: str = "show_desktop") -> str:
    act = str(action).lower()
    if act == "show_desktop":
        _combo([_VK["win"], _VK["d"]])
    elif act == "switch":
        _combo([_VK["alt"], _VK["tab"]])
    elif act == "close_active":
        _combo([_VK["alt"], _VK["f4"]])
    elif act == "snap_left":
        _combo([_VK["win"], _VK["left"]])
    elif act == "snap_right":
        _combo([_VK["win"], _VK["right"]])
    elif act == "maximize":
        _combo([_VK["win"], _VK["up"]])
    else:
        return "الحركة دي مش معروفة."
    return f"نفذت {action}."


@tool("lock_screen", "اقفل شاشة الجهاز.", {})
def t_lock() -> str:
    if IS_WIN:
        try:
            ctypes.windll.user32.LockWorkStation()
            return "قفلت الشاشة."
        except Exception:
            return "مقدرتش أقفل الشاشة."
    return "القفل متاح على ويندوز بس."


@tool("power", "اقفل الجهاز او اعمله ريستارت او نايم (shutdown, restart, sleep).",
      {"mode": _p("shutdown او restart او sleep"), "delay_s": _p("التأخير بالثواني", "integer", False)})
def t_power(mode: str = "shutdown", delay_s: int = 10) -> str:
    if not IS_WIN:
        return "التحكم في الطاقة متاح على ويندوز بس."
    mode = str(mode).lower()
    if mode == "sleep":
        ctypes.windll.powrprof.SetSuspendState(0, 1, 0)
        return "الجهاز داخل في وضع النوم."
    flag = "/s" if mode == "shutdown" else "/r"
    subprocess.Popen(["shutdown", flag, "/t", str(int(delay_s))],
                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return f"تمام، هعمل {mode} بعد {delay_s} ثانية."


@tool("cancel_power", "الغي عملية قفل او ريستارت كانت مجدولة.", {})
def t_cancel_power() -> str:
    if IS_WIN:
        subprocess.Popen(["shutdown", "/a"],
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return "لغيت الأمر."
    return "مش متاح."


@tool("close_app", "اقفل برنامج شغال بالاسم.", {"name": _p("اسم البرنامج")})
def t_close_app(name: str = "") -> str:
    if not IS_WIN:
        return "مش متاح."
    exe = _APPS.get(_normalise(name)) or name
    if exe.endswith(":"):
        return "ده تطبيق من المتجر، اقفله من الشباك نفسه."
    exe = exe if exe.lower().endswith(".exe") else exe + ".exe"
    subprocess.Popen(["taskkill", "/IM", exe, "/F"],
                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return f"قفلت {name}."


@tool("brightness", "اظبط سطوع الشاشة من 0 لـ 100 (لابتوب).",
      {"level": _p("النسبة", "integer")})
def t_brightness(level: int = 60) -> str:
    if not IS_WIN:
        return "مش متاح."
    level = max(0, min(100, int(level)))
    script = (
        "(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods)"
        f".InvokeBrightness(1,{level})"
    )
    subprocess.Popen(["powershell", "-NoProfile", "-Command", script],
                     creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return f"ظبطت السطوع على {level}%."


@tool("create_note", "احفظ ملاحظة في ملف الملاحظات.", {"text": _p("نص الملاحظة")})
def t_create_note(text: str = "") -> str:
    NOTES_DIR.mkdir(parents=True, exist_ok=True)
    stamp = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    with NOTES_FILE.open("a", encoding="utf-8") as fh:
        fh.write(f"- [{stamp}] {text}\n")
    return "سجلت الملاحظة."


@tool("read_notes", "اقرا آخر الملاحظات المسجلة.", {})
def t_read_notes() -> str:
    if not NOTES_FILE.exists():
        return "مفيش ملاحظات لسه."
    lines = NOTES_FILE.read_text("utf-8").strip().splitlines()[-10:]
    return "\n".join(lines) or "مفيش ملاحظات."


@tool("remember", "احفظ معلومة عن المستخدم تفيدك بعدين.", {"text": _p("المعلومة")})
def t_remember(text: str = "") -> str:
    NOTES_DIR.mkdir(parents=True, exist_ok=True)
    with MEMORY_FILE.open("a", encoding="utf-8") as fh:
        fh.write(f"- {text}\n")
    return "حفظت المعلومة."


@tool("recall", "دوّر في المعلومات المحفوظة عن المستخدم.", {"query": _p("كلمة البحث")})
def t_recall(query: str = "") -> str:
    if not MEMORY_FILE.exists():
        return "لسه معنديش معلومات محفوظة."
    hits = [ln.strip() for ln in MEMORY_FILE.read_text("utf-8").splitlines()
            if query.lower() in ln.lower()]
    return "\n".join(hits[-8:]) if hits else "ملقيتش حاجة عنها."


@tool("find_files", "دوّر على ملف بالاسم في مجلدات المستخدم.", {"query": _p("جزء من اسم الملف")})
def t_find_files(query: str = "") -> str:
    query = query.lower()
    roots = [HOME / "Desktop", HOME / "Documents", HOME / "Downloads", HOME / "Pictures"]
    found: list[str] = []
    for root in roots:
        if not root.exists():
            continue
        for path in root.rglob("*"):
            if query in path.name.lower():
                found.append(str(path))
                if len(found) >= 8:
                    break
        if len(found) >= 8:
            break
    return "\n".join(found) if found else "ملقيتش ملفات بالاسم ده."


@tool("open_path", "افتح ملف او فولدر على الجهاز.", {"path": _p("المسار")})
def t_open_path(path: str = "") -> str:
    p = Path(os.path.expandvars(path)).expanduser()
    if not p.exists():
        return "المسار ده مش موجود."
    return "فتحته." if _launch(str(p)) else "مقدرتش أفتحه."


@tool("get_time", "الساعة كام دلوقتي.", {})
def t_time() -> str:
    now = dt.datetime.now()
    return now.strftime("الساعة %I:%M %p").replace("AM", "ص").replace("PM", "م")


@tool("get_date", "تاريخ النهارده كام.", {})
def t_date() -> str:
    days = ["الاثنين", "الثلاثاء", "الأربعاء", "الخميس", "الجمعة", "السبت", "الأحد"]
    today = dt.date.today()
    return f"النهارده {days[today.weekday()]} {today.day}/{today.month}/{today.year}"


@tool("system_info", "حالة الجهاز: البطارية والذاكرة.", {})
def t_system_info() -> str:
    bits = []
    try:
        import psutil  # optional
        mem = psutil.virtual_memory()
        bits.append(f"الرام مستخدمة {mem.percent:.0f}%")
    except Exception:
        pass
    if IS_WIN:
        class _POWER(ctypes.Structure):
            _fields_ = [("ACLineStatus", ctypes.c_byte), ("BatteryFlag", ctypes.c_byte),
                        ("BatteryLifePercent", ctypes.c_byte), ("Reserved1", ctypes.c_byte),
                        ("BatteryLifeTime", ctypes.c_ulong), ("Reserved2", ctypes.c_ulong)]
        status = _POWER()
        if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(status)):
            if status.BatteryLifePercent != 255:
                bits.append(f"البطارية {status.BatteryLifePercent}%")
    return "، ".join(bits) or "مش قادر أقرا حالة الجهاز."


@tool("clipboard_write", "حط نص في الكليبورد.", {"text": _p("النص")})
def t_clipboard_write(text: str = "") -> str:
    if not IS_WIN:
        return "مش متاح."
    try:
        ctypes.windll.user32.OpenClipboard(None)
        ctypes.windll.user32.EmptyClipboard()
        data = text.encode("utf-16-le") + b"\x00\x00"
        handle = ctypes.windll.kernel32.GlobalAlloc(0x0042, len(data))
        ptr = ctypes.windll.kernel32.GlobalLock(handle)
        ctypes.memmove(ptr, data, len(data))
        ctypes.windll.kernel32.GlobalUnlock(handle)
        ctypes.windll.user32.SetClipboardData(13, handle)
        ctypes.windll.user32.CloseClipboard()
        return "حطيت النص في الكليبورد."
    except Exception as exc:
        return f"مقدرتش ({exc})."


def run(name: str, args: dict | None = None) -> str:
    """Execute a tool by name. Always returns a human readable string."""
    fn = HANDLERS.get(name)
    if fn is None:
        return f"الأداة {name} مش موجودة."
    args = args or {}
    try:
        return str(fn(**args))
    except TypeError:
        try:
            return str(fn())
        except Exception as exc:
            return f"حصل خطأ في {name}: {exc}"
    except Exception as exc:
        return f"حصل خطأ في {name}: {exc}"


def describe() -> list:
    return SCHEMAS


# --------------------------------------------------------------------------
# Offline intent matching (works with no LLM at all)
# --------------------------------------------------------------------------
_INTENTS = [
    (r"(?:افتح|open)\s+(?:برنامج\s+)?(.+)", "open_app", "name"),
    (r"(?:ابحث|دور)\s+(?:عن|علي|على)\s+(.+)", "web_search", "query"),
    (r"(?:علي|ارفع|زود)\s+(?:الصوت|صوتك)", "change_volume", "direction=up"),
    (r"(?:وطي|قلل|نزل)\s+(?:الصوت|صوتك)", "change_volume", "direction=down"),
    (r"(?:اكتم|اسكت)\s*(?:الصوت)?", "mute", None),
    (r"(?:لقطة|صور|خد صورة)\s*(?:شاشة|الشاشة)?", "screenshot", None),
    (r"(?:اقفل|قفل)\s+(?:الشاشة|الجهاز)", "lock_screen", None),
    (r"(?:الساعة|الوقت)\s*(?:كام|ايه)", "get_time", None),
    (r"(?:التاريخ|تاريخ)\s*(?:النهارده|اليوم)?", "get_date", None),
    (r"(?:شغل|كمل)\s*(?:الموسيقى|الاغنية|المزيكا)?", "media", "action=play_pause"),
    (r"(?:وقف|اعمل)\s*(?:باز|pause)", "media", "action=play_pause"),
    (r"(?:الاغنية|التراك)\s*(?:اللي بعدها|التالي)", "media", "action=next"),
    (r"(?:اكتب|سجل)\s+(?:ملاحظة|نوت)\s*(.+)", "create_note", "text"),
]


def builtin_intent(text: str) -> tuple[str, dict] | None:
    low = _normalise(text)
    for raw_pattern, name, arg in _INTENTS:
        pattern = _normalise(raw_pattern)
        match = re.search(pattern, low)
        if not match:
            continue
        if arg is None:
            return name, {}
        if "=" in arg:
            key, value = arg.split("=", 1)
            return name, {key: value}
        return name, {arg: match.group(1).strip()}
    return None
