import base64, difflib, glob, io, json, math, os, queue, re, sys, threading, time, wave, webbrowser, datetime, winreg
import xml.etree.ElementTree as ET
import ctypes, subprocess, tempfile, urllib.parse
import ast, operator, random, shutil, secrets
import tkinter as tk
from tkinter import ttk, simpledialog, filedialog
import numpy as np, requests, sounddevice as sd, pythoncom, win32com.client
from openwakeword.model import Model
from PIL import Image, ImageFilter, ImageTk

MODEL = "gemini-3.5-flash-lite"
CFG = os.path.join(os.environ["APPDATA"], "jarvis.json")
MEMORY = os.path.join(os.environ["APPDATA"], "jarvis-memory.txt")
THEMES = {"Ember": ("#0a0605", "#1c100b", "#ffb347"), "Midnight": ("#050914", "#101a33", "#6fd3ff"), "Graphite": ("#1b1d22", "#2a2e37", "#8cf0b4")}
ORBS = {"Fire": ((370, 210, 120), 1.0, (0, 1, 2)), "Ocean": ((370, 220, 140), .6, (2, 1, 0)), "Nebula": ((340, 180, 130), 1.3, (0, 2, 1))}
cfg = {"theme": "Ember", "orb": "Fire", "icon": "Fire", "city": "", "speed": 0, "dim": 70, "hide": 2, "auto": True, "brief": True, "items": [], "voice": "Ryan (British)", "mode": "Normal"}
VOICES = {"Ryan (British)": "en-GB-RyanNeural", "Thomas (British)": "en-GB-ThomasNeural", "Sonia (British)": "en-GB-SoniaNeural"}
attached = []
SITES = dict(netflix="netflix.com", spotify="open.spotify.com", instagram="instagram.com", github="github.com", reddit="reddit.com", linkedin="linkedin.com", amazon="amazon.in", flipkart="flipkart.com", canva="canva.com", meet="meet.google.com", zoom="zoom.us", ncert="ncert.nic.in", khan="khanacademy.org", maps="maps.google.com", photos="photos.google.com", docs="docs.google.com")
K = dict(ctrl=0x11, shift=0x10, alt=0x12, win=0x5B, tab=9, pgup=0x21, pgdn=0x22, left=0x25, up=0x26, right=0x27, down=0x28, f4=0x73, f5=0x74, f11=0x7A, plus=0xBB, minus=0xBD, dot=0xBE)
HOTKEYS = {"copy": "ctrl c", "paste": "ctrl v", "cut": "ctrl x", "undo": "ctrl z", "redo": "ctrl y", "select all": "ctrl a", "save file": "ctrl s", "print page": "ctrl p", "new tab": "ctrl t", "close tab": "ctrl w", "reopen tab": "ctrl shift t", "next tab": "ctrl tab", "refresh": "f5", "zoom in": "ctrl plus", "zoom out": "ctrl minus", "full screen": "f11", "minimise window": "win down", "maximise window": "win up", "switch window": "alt tab", "close window": "alt f4", "snip": "win shift s", "emoji": "win dot", "clipboard history": "win v", "task view": "win tab", "scroll down": "pgdn", "scroll up": "pgup", "next slide": "right", "previous slide": "left"}
TOOLS = {"night light": "ms-settings:nightlight", "storage settings": "ms-settings:storagesense", "app settings": "ms-settings:appsfeatures", "windows update": "ms-settings:windowsupdate", "privacy settings": "ms-settings:privacy", "power settings": "ms-settings:powersleep", "notification settings": "ms-settings:notifications", "mouse settings": "ms-settings:mousetouchpad", "keyboard settings": "ms-settings:typing", "date settings": "ms-settings:dateandtime", "snipping tool": "snippingtool.exe", "on screen keyboard": "osk.exe", "magnifier": "magnify.exe", "device manager": "devmgmt.msc", "disk cleanup": "cleanmgr.exe", "character map": "charmap.exe"}

MODES = {
    "Normal": ("Ember", False, "", "Everyday help."),
    "Study": ("Midnight", True, "Act as a tutor: explain step by step and end with one question to check understanding.", "Tutor-style answers, quiet reminders."),
    "Focus": ("Graphite", True, "Answer in one sentence and remind them to get back to work.", "Starts a 25 minute timer, quiet reminders."),
    "Movie": ("Graphite", True, "Answer in very few words.", "Soft voice, floating orb hidden."),
    "Night": ("Midnight", False, "Be gentle and very brief.", "Soft voice and calm replies.")}

def set_mode(name):
    cfg["mode"], cfg["theme"] = name, MODES[name][0]
    if MODES[name][1]: quiet.set()
    else: quiet.clear()
    if name == "Focus": more("focus 25 minutes")
    ui.put(("save", "")); ui.put(("rebuild", name))
    return name + " mode on."

def press(combo):
    codes = [K.get(k) or ord(k.upper()) for k in combo.split()]
    for c in codes: ctypes.windll.user32.keybd_event(c, 0, 0, 0)
    for c in reversed(codes): ctypes.windll.user32.keybd_event(c, 0, 2, 0)
meeting, quiet = threading.Event(), threading.Event()
PAGES = {"whatsapp": "https://web.whatsapp.com", "new email": "https://mail.google.com/mail/?view=cm", "my calendar": "https://calendar.google.com", "my drive": "https://drive.google.com", "classroom": "https://classroom.google.com", "translator": "https://translate.google.com"}
SEARCH = {r"play (.+) on youtube": "https://www.youtube.com/results?search_query=", r"directions to (.+)": "https://www.google.com/maps/dir/?api=1&destination=", r"wikipedia (.+)": "https://en.wikipedia.org/w/index.php?search="}
PANELS = {"wifi settings": "ms-settings:network-wifi", "bluetooth settings": "ms-settings:bluetooth", "display settings": "ms-settings:display", "sound settings": "ms-settings:sound", "battery settings": "ms-settings:batterysaver", "task manager": "taskmgr.exe", "control panel": "control.exe"}
if os.path.exists(CFG):
    with open(CFG, encoding="utf-8") as f: cfg.update(json.load(f))
ui, typed, announce, history, cache = queue.Queue(), queue.Queue(), queue.Queue(), [], {}
talk, hush, greet = threading.Event(), threading.Event(), threading.Event()
hand, sound = {"zoom": 1.0, "on": False}, {"level": 0.0, "floor": 300, "soft": False}

N = 14000
_i = np.arange(N) + .5
_y = 1 - 2 * _i / N
_a = _i * 2.39996
P = np.stack([np.cos(_a) * np.sqrt(1 - _y * _y), _y, np.sin(_a) * np.sqrt(1 - _y * _y)], 1)
SEED = np.random.default_rng(3).random((500, 3))

def render(t, zoom, energy, size=360, tint=(370, 210, 120), flare=1.0, bg=(8, 4, 6), order=(0, 1, 2)):
    x, y, z = P.T
    flame = np.sin(5 * x + t * 2.1) * np.sin(6 * y - t * 2.7) * np.sin(5 * z + t * 1.6)
    r = 1 + flare * (.17 + .28 * energy) * np.clip(flame, 0, 1) ** .9 + .05 * flame + .025 * np.sin(t * 1.8)
    r[::4] *= .42 + .05 * np.sin(t * 5 + x[::4] * 8)
    a = t * .35
    xr, zr = x * np.cos(a) - z * np.sin(a), x * np.sin(a) + z * np.cos(a)
    scale = size * .31 * zoom
    px, py = size / 2 + xr * r * scale, size / 2 + y * r * scale
    w = .22 + .22 * (zr + 1) + .9 * np.clip(flame, 0, 1)
    ang = SEED[:, 0] * 6.283 + t * .2
    rise = (SEED[:, 1] + t * (.06 + .1 * SEED[:, 2])) % 1
    px = np.concatenate([px, size / 2 + np.cos(ang) * (.6 + rise) * scale])
    py = np.concatenate([py, size / 2 + np.sin(ang) * (.6 + rise) * scale - rise * 40])
    w = np.concatenate([w, 1.6 * (1 - rise)])
    buf = np.zeros((size, size), np.float32)
    ok = (px >= 0) & (px < size - 1) & (py >= 0) & (py < size - 1)
    np.add.at(buf, (py[ok].astype(int), px[ok].astype(int)), w[ok])
    base = Image.fromarray(np.clip(buf * 165, 0, 255).astype(np.uint8))
    near = np.asarray(base.filter(ImageFilter.GaussianBlur(3)), np.float32)
    far = np.asarray(base.filter(ImageFilter.GaussianBlur(18)), np.float32)
    v = (np.asarray(base, np.float32) + near * 1.7 + far * 2.0) / 255
    glow = np.stack([v * tint[0], v ** 1.55 * tint[1], v ** 3 * tint[2]], 2)[:, :, list(order)]
    rgb = glow + np.array(bg)
    return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8))

def save():
    with open(CFG, "w", encoding="utf-8") as f: json.dump(cfg, f, indent=1)

def autostart(on):
    key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE)
    if on: winreg.SetValueEx(key, "Jarvis", 0, winreg.REG_SZ, f'"{sys.executable}"')
    else:
        try: winreg.DeleteValue(key, "Jarvis")
        except FileNotFoundError: pass

def apps():
    found = {"notepad": "notepad.exe", "calculator": "calc.exe", "file explorer": "explorer.exe", "settings": "ms-settings:", "paint": "mspaint.exe", "camera": "microsoft.windows.camera:"}
    for root_dir in (os.environ.get("APPDATA", ""), os.environ.get("PROGRAMDATA", "")):
        for p in glob.glob(os.path.join(root_dir, "Microsoft", "Windows", "Start Menu", "**", "*.lnk"), recursive=True):
            found[os.path.basename(p)[:-4].lower()] = p
    return found

def launch(name):
    found, name = apps(), name.lower().strip(" .")
    hits = [k for k in found if name in k] or difflib.get_close_matches(name, found, 1, .6)
    if not hits: return f"I could not find {name} on this laptop."
    best = min(hits, key=len)
    os.startfile(found[best])
    return "Opening " + best + "."

def weather():
    if not cfg["city"]: return "Add your city in Settings, then ask me again."
    place = requests.get("https://geocoding-api.open-meteo.com/v1/search", params={"name": cfg["city"], "count": 1}, timeout=10).json()["results"][0]
    d = requests.get("https://api.open-meteo.com/v1/forecast", timeout=10, params={"latitude": place["latitude"], "longitude": place["longitude"], "timezone": "auto",
        "current": "temperature_2m", "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max", "forecast_days": 1}).json()
    day = d["daily"]
    return f"{place['name']}: {d['current']['temperature_2m']:.0f} degrees now, high {day['temperature_2m_max'][0]:.0f}, low {day['temperature_2m_min'][0]:.0f}, rain chance {day['precipitation_probability_max'][0]} percent."

def news():
    feed = requests.get("https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en", timeout=10).content
    return "Top headlines. " + ". ".join(i.findtext("title").rsplit(" - ", 1)[0] for i in ET.fromstring(feed).findall(".//item")[:4]) + "."

def cached(fn):
    key = (fn.__name__, cfg["city"])
    if key not in cache or time.time() - cache[key][0] > 900: cache[key] = (time.time(), fn())
    return cache[key][1]

def ask(parts):
    memory = ""
    if os.path.exists(MEMORY):
        with open(MEMORY, encoding="utf-8") as f: memory = f.read()[-1500:]
    system = ("You are Jarvis, a calm assistant and study helper. Reply in the user's language (English or Kannada). Be brief, "
        "but explain step by step when they are stuck. If asked to quiz, ask one question at a time. Commands go on their own lines: "
        "OPEN: app name or https address | ADD: Task, Homework, Reminder or Alarm|YYYY-MM-DD HH:MM or blank|text | REMEMBER: fact (only when asked) | WEATHER | NEWS | CMD: one of [timer 5 minutes, start stopwatch, stop stopwatch, take a screenshot, my plan, brief me, read my notes, note text, show camera, hide camera, take a photo, volume up, volume down, mute, mouse on, mouse off, slide mode on, slide mode off, gesture test, stop gesture test, any website or keyboard action like scroll down or new tab, type text, start meeting notes, stop meeting notes, quiet on, quiet off, show desktop, new password, export planner, pause, next song, battery, storage, copy that]. If a spoken request needs their screen or copied text, tell them to type it, for example: explain my screen. "
        f"{MODES[cfg['mode']][2]} Now: {datetime.datetime.now():%Y-%m-%d %H:%M %A}. Planner: {json.dumps([i for i in cfg['items']][-15:])}. Saved facts: {memory}")
    r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent", headers={"x-goog-api-key": cfg.get("key", "")}, timeout=30,
        json={"system_instruction": {"parts": [{"text": system}]}, "contents": history + [{"role": "user", "parts": parts}]})
    if not r.ok: raise RuntimeError(r.json().get("error", {}).get("message", r.status_code))
    return "".join(p.get("text", "") for p in r.json()["candidates"][0]["content"]["parts"])

def speak_natural(text):
    import edge_tts
    name = "kn-IN-GaganNeural" if re.search("[\u0c80-\u0cff]", text) else VOICES[cfg["voice"]]
    path = os.path.join(tempfile.gettempdir(), f"jarvis-{time.time_ns()}.mp3")
    edge_tts.Communicate(text, name, rate=f"{cfg['speed'] * 8 - (15 if sound['soft'] else 0):+d}%", volume="-60%" if sound["soft"] else "+0%").save_sync(path)
    buf = ctypes.create_unicode_buffer(64)
    mci = lambda c: ctypes.windll.winmm.mciSendStringW(c, buf, 64, 0)
    if mci(f'open "{path}" type mpegvideo alias jv'): raise RuntimeError("cannot play audio")
    mci("play jv")
    while not hush.is_set():
        time.sleep(.08); mci("status jv mode")
        if buf.value != "playing": break
    mci("close jv"); os.remove(path)

KEYS = {"volume up": (0xAF, 5), "volume down": (0xAE, 5), "mute": (0xAD, 1), "unmute": (0xAD, 1), "pause": (0xB3, 1), "play": (0xB3, 1), "next song": (0xB0, 1), "previous song": (0xB1, 1)}

def calculate(expr):
    ops = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.Div: operator.truediv, ast.Mod: operator.mod}
    def walk(n):
        if isinstance(n, ast.Constant) and type(n.value) in (int, float): return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in ops: return ops[type(n.op)](walk(n.left), walk(n.right))
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub): return -walk(n.operand)
        raise ValueError
    try: return f"That is {round(walk(ast.parse(expr, mode='eval').body), 6):g}."
    except ZeroDivisionError: return "I cannot divide by zero."
    except Exception: return None

watch_start = []

def extras(low):
    for mode in MODES:
        if low in (mode.lower() + " mode", "start " + mode.lower() + " mode"): return set_mode(mode)
    name = low.removeprefix("open ")
    if name in SITES: webbrowser.open("https://" + SITES[name]); return "Opening " + name + "."
    if name in TOOLS: os.startfile(TOOLS[name]); return "Opening " + name + "."
    if low in HOTKEYS: press(HOTKEYS[low]); return "Done."
    if low.startswith("type "):
        subprocess.run("clip", input=low[5:].encode("utf-16"), creationflags=0x08000000); press("ctrl v"); return "Typed."
    modes = {"mouse on": ("mouse", True), "mouse off": ("mouse", False), "slide mode on": ("slides", True), "slide mode off": ("slides", False), "gesture test": ("test", True), "stop gesture test": ("test", False)}
    if low in modes:
        key, on = modes[low]; hand[key] = on
        if key == "test": hand["show"] = on
        if on and not hand["on"]: ui.put(("camera", ""))
        return low.capitalize() + "."
    if low in ("show camera", "hide camera"):
        hand["show"] = low == "show camera"
        if hand["show"] and not hand["on"]: ui.put(("camera", ""))
        return "Done."
    if low == "take a photo":
        if hand.get("frame") is None: return "Turn on Gestures first."
        Image.fromarray(hand["frame"]).save(os.path.join(os.path.expanduser("~"), f"photo-{time.time_ns()}.jpg"))
        return "Photo saved in your user folder."
    if low in PAGES: webbrowser.open(PAGES[low]); return "Opening " + low + "."
    name = low.removeprefix("open ")
    if name in PANELS: os.startfile(PANELS[name]); return "Opening " + name + "."
    for pattern, url in SEARCH.items():
        m = re.match(pattern + "$", low)
        if m: webbrowser.open(url + urllib.parse.quote(m[1])); return "Here you go."
    if low == "show desktop":
        for key, flag in ((0x5B, 0), (0x44, 0), (0x44, 2), (0x5B, 2)): ctypes.windll.user32.keybd_event(key, 0, flag, 0)
        return "Done."
    if low == "new password":
        word = "".join(secrets.choice("abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789!@#$%") for _ in range(16))
        subprocess.run("clip", input=word.encode("ascii"), creationflags=0x08000000)
        return "A strong password is on your clipboard. Save it somewhere safe."
    m = re.match(r"convert ([\d.]+) ?(km|miles|kg|pounds|celsius|fahrenheit)$", low)
    if m:
        try: value = float(m[1])
        except ValueError: return "That is not a number."
        out, unit = {"km": (value * .621371, "miles"), "miles": (value / .621371, "kilometres"), "kg": (value * 2.20462, "pounds"), "pounds": (value / 2.20462, "kilograms"), "celsius": (value * 9 / 5 + 32, "Fahrenheit"), "fahrenheit": ((value - 32) * 5 / 9, "Celsius")}[m[2]]
        return f"{out:.2f} {unit}."
    m = re.match(r"days until (\d{4}-\d\d-\d\d)$", low)
    if m:
        try: return f"{(datetime.date.fromisoformat(m[1]) - datetime.date.today()).days} days."
        except ValueError: return "That date does not exist."
    m = re.match(r"(?:pick|choose) (.+) or (.+)", low)
    if m: return f"I would go with {random.choice(m.groups())}."
    if low == "motivate me": return random.choice(("Start with five minutes. Momentum does the rest.", "One page now beats ten pages someday.", "You only need to do the next small step."))
    if low in ("quiet on", "do not disturb"): quiet.set(); return "Quiet mode on. Only alarms will speak."
    if low == "quiet off": quiet.clear(); return "Quiet mode off."
    if low == "start meeting notes": meeting.set(); return "Meeting notes on. Please tell people you are transcribing. Type stop meeting notes to finish."
    if low == "stop meeting notes": meeting.clear(); return "Stopped. The notes are in your user folder."
    if low == "clear chat": chat.clear(); history.clear(); ui.put(("clear", "")); return "Cleared."
    if low == "export planner":
        with open(os.path.join(os.path.expanduser("~"), "jarvis-planner.txt"), "w", encoding="utf-8") as f:
            f.writelines(f"{i['kind']}: {i['text']} {i['when']}\n" for i in cfg["items"])
        return "Planner saved in your user folder."

def more(low):
    found = extras(low)
    if found: return found
    m = re.match(r"(?:set |start )?(?:a )?(timer|focus)(?: for)? (\d+) ?(second|minute|hour)", low)
    if m:
        seconds = int(m[2]) * {"second": 1, "minute": 60, "hour": 3600}[m[3]]
        t = threading.Timer(seconds, announce.put, [f"Your {m[2]} {m[3]} {m[1]} is over."]); t.daemon = True; t.start()
        return f"{m[1].title()} started for {m[2]} {m[3]}s."
    if low == "start stopwatch": watch_start[:] = [time.time()]; return "Stopwatch started."
    if low == "stop stopwatch":
        return f"{int(time.time() - watch_start.pop())} seconds." if watch_start else "The stopwatch is not running."
    m = re.match(r"(?:calculate|what is) ([\d\s.+*/%()x-]+)$", low)
    if m: return calculate(m[1].replace("x", "*").strip())
    if low in ("my plan", "what's my plan", "what is my plan", "my tasks"):
        left = [f"{i['kind']}: {i['text']} {i['when']}" for i in cfg["items"] if not i["done"]]
        return ". ".join(left[:8]) if left else "Your planner is clear."
    if low == "brief me": return f"{cached(weather)} {cached(news)} {more('my plan')}"
    notes = os.path.join(os.path.expanduser("~"), "jarvis-notes.txt")
    if low.startswith(("note ", "note: ", "take a note ")):
        with open(notes, "a", encoding="utf-8") as f: f.write(re.sub(r"^(take a )?note:? ", "", low) + "\n")
        return "Noted."
    if low == "read my notes":
        if not os.path.exists(notes): return "You have no notes yet."
        with open(notes, encoding="utf-8") as f: return ". ".join(f.read().splitlines()[-5:])
    if low == "take a screenshot":
        from PIL import ImageGrab
        path = os.path.join(os.path.expanduser("~"), f"screenshot-{time.time_ns()}.png"); ImageGrab.grab().save(path)
        return "Screenshot saved in your user folder."
    m = re.match(r"open (?:my )?(downloads|documents|pictures|music|videos|desktop)(?: folder)?$", low)
    if m: os.startfile(os.path.join(os.path.expanduser("~"), m[1].title())); return "Opening " + m[1] + "."
    if low == "storage":
        d = shutil.disk_usage(os.path.expanduser("~")); return f"{d.free // 2**30} gigabytes are free."
    if low == "flip a coin": return random.choice(("Heads.", "Tails."))
    if low == "roll a dice": return f"You got {random.randint(1, 6)}."
    if low == "copy that":
        last = next((h["parts"][0]["text"] for h in reversed(history) if h["role"] == "model"), "")
        subprocess.run("clip", input=last.encode("utf-16"), creationflags=0x08000000); return "Copied my last answer."
    if low in ("help", "what can you do"):
        return "Try: timer 5 minutes, calculate 45 x 12, my plan, brief me, note buy a pen, read my notes, take a screenshot, open downloads, storage, or copy that. Also: play a song on youtube, directions to a place, wikipedia a topic, whatsapp, new email, wifi settings, task manager, show desktop, new password, convert 5 km, days until 2027-03-01, pick tea or coffee, motivate me, quiet on, start meeting notes, export planner, clear chat. Ask me to translate, define, summarise, rewrite, quiz you, draft an email or make a study plan. New: netflix, spotify, instagram, github, meet, khan; scroll down, new tab, close tab, snip, undo, next slide; night light, magnifier; type hello; mouse on; slide mode on; gesture test."

def quick(low):
    extra = more(low)
    if extra: return extra
    if low in KEYS:
        code, times = KEYS[low]
        for _ in range(times): ctypes.windll.user32.keybd_event(code, 0, 0, 0); ctypes.windll.user32.keybd_event(code, 0, 2, 0)
        return "Done."
    if low in ("time", "what time is it", "what is the time"): return f"It is {datetime.datetime.now():%I:%M %p}."
    if low in ("battery", "battery level"):
        status = (ctypes.c_byte * 12)(); ctypes.windll.kernel32.GetSystemPowerStatus(status)
        return f"Battery is at {status[2]} percent." if 0 <= status[2] <= 100 else "I cannot read the battery."
    if low == "lock my laptop": ctypes.windll.user32.LockWorkStation(); return "Locked."
    m = re.match(r"search (?:for )?(.+)", low)
    if m: webbrowser.open("https://www.google.com/search?q=" + urllib.parse.quote(m[1])); return "Searching."

def context(note):
    """Screen and clipboard are read only when you ask for them."""
    extra, low = [], note.lower()
    if "my screen" in low:
        from PIL import ImageGrab
        out = io.BytesIO(); ImageGrab.grab().convert("RGB").save(out, "JPEG", quality=75)
        extra.append({"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(out.getvalue()).decode()}})
    if "clipboard" in low or "i copied" in low:
        clip = subprocess.run(["powershell", "-NoProfile", "-Command", "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-Clipboard -Raw"], capture_output=True, encoding="utf-8", errors="ignore", creationflags=0x08000000).stdout
        extra.append({"text": "Copied text:\n" + clip[:6000]})
    if any(w in low for w in ("holding", "look at this", "camera", "how do i look")):
        if hand.get("frame") is not None:
            out = io.BytesIO(); Image.fromarray(hand["frame"]).save(out, "JPEG", quality=80)
            extra.append({"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(out.getvalue()).decode()}})
        else: extra.append({"text": "The camera is off. Tell them to turn on Gestures."})
    return extra + attached

def say(voice, text):
    ui.put(("log", "Jarvis: " + text)); ui.put(("state", "Speaking"))
    try:
        hush.clear()
        if cfg["mode"] in ("Movie", "Night"): sound["soft"] = True
        try: return speak_natural(text.replace("*", "").replace("#", ""))
        except Exception as e: ui.put(("log", f"(Natural voice unavailable, using Windows voice: {e})"))
        voice.Rate, voice.Volume = cfg["speed"] - (2 if sound["soft"] else 0), 30 if sound["soft"] else 100
        voice.Speak(text.replace("*", ""), 1)
        while not voice.WaitUntilDone(80):
            if hush.is_set(): voice.Speak("", 3); break
    except Exception: ui.put(("log", "(Your laptop has no voice for this language.)"))

def answer(voice, parts, note):
    ui.put(("state", "Thinking"))
    try:
        low = note.lower().strip(" ?.!")
        done = quick(low)
        if done: return say(voice, done)
        m = re.match(r"(?:open|run|launch|start) (.+)", low)
        if m and not m[1].startswith("http"): return say(voice, launch(m[1]))
        if "weather" in low and len(low) < 40: return say(voice, cached(weather))
        if "news" in low and len(low) < 40: return say(voice, cached(news))
        out = []
        for line in ask(parts + context(note)).splitlines():
            cmd, _, arg = line.strip().partition(":")
            arg = arg.strip()
            if cmd == "OPEN":
                if arg.startswith("https://"): webbrowser.open(arg)
                else: out.append(launch(arg))
            elif cmd == "CMD": out.append(quick(arg.lower()) or "I could not do that.")
            elif cmd == "ADD" and arg.count("|") == 2:
                ui.put(("add", arg.split("|"))); out.append("Added to your planner.")
            elif cmd == "REMEMBER":
                with open(MEMORY, "a", encoding="utf-8") as f: f.write(arg + "\n")
                out.append("I will remember that.")
            elif cmd in ("WEATHER", "NEWS"): out.append(cached(weather if cmd == "WEATHER" else news))
            else: out.append(line)
        text = " ".join(out).strip() or "Done."
        history.extend([{"role": "user", "parts": [{"text": note}]}, {"role": "model", "parts": [{"text": text}]}]); del history[:-8]
        say(voice, text)
    except Exception as e: ui.put(("log", f"Problem: {e}"))

def record(stream):
    frames, quiet, levels, start = [], 0, [], time.time()
    while time.time() - start < 25:
        block, _ = stream.read(1280); frames.append(block.copy())
        rms = float(np.sqrt(np.mean(block.astype(float) ** 2))); sound["level"] = min(1, rms / 3000)
        if rms > sound["floor"]: levels.append(rms); quiet = 0
        else: quiet += .08
        if (levels and quiet > 1.4) or (not levels and quiet > 5): break
    if not levels: return None
    sound["soft"] = float(np.median(levels)) < sound["floor"] * 2.5
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(np.concatenate(frames).tobytes())
    return base64.b64encode(out.getvalue()).decode()

def hello(voice):
    hour = datetime.datetime.now().hour
    text = f"Hey there, good {'morning' if hour < 12 else 'afternoon' if hour < 17 else 'evening'}."
    today = str(datetime.date.today())
    if cfg["brief"] and cfg.get("briefed") != today:
        try:
            text += " " + (cached(weather) + " " if cfg["city"] else "") + cached(news)
            cfg["briefed"] = today; ui.put(("save", ""))
        except Exception: pass
    sound["soft"] = False; ui.put(("show", "")); say(voice, text)

def brain():
    pythoncom.CoInitialize()
    voice = win32com.client.Dispatch("SAPI.SpVoice")
    for v in voice.GetVoices():
        if any(n in v.GetDescription() for n in ("George", "Ryan", "Daniel")): voice.Voice = v
    hello(voice)
    while True:
        try:
            wake = Model(wakeword_models=["hey_jarvis"], inference_framework="onnx")
            with sd.InputStream(samplerate=16000, channels=1, dtype="int16") as mic:
                noise = [np.sqrt(np.mean(mic.read(1280)[0].astype(float) ** 2)) for _ in range(12)]
                sound["floor"] = min(600, max(120, float(np.median(noise)) * 2.5))
                while True:
                    ui.put(("state", "Say: Hey Jarvis"))
                    while True:
                        if greet.is_set(): greet.clear(); hello(voice); break
                        if not announce.empty(): sound["soft"] = False; ui.put(("show", "")); say(voice, announce.get()); break
                        if not typed.empty():
                            q = typed.get(); sound["soft"] = False; ui.put(("log", "You: " + q)); answer(voice, [{"text": q}], q); break
                        if meeting.is_set():
                            ui.put(("state", "Taking meeting notes"))
                            audio = record(mic)
                            if audio:
                                try:
                                    words = ask([{"text": "Write only the exact words spoken in this audio. No commands."}, {"inline_data": {"mime_type": "audio/wav", "data": audio}}]).strip()
                                    with open(os.path.join(os.path.expanduser("~"), "jarvis-meeting.txt"), "a", encoding="utf-8") as f: f.write(words + "\n")
                                    ui.put(("log", ("Question heard: " if "?" in words else "Heard: ") + words))
                                except Exception as e: ui.put(("log", f"Problem: {e}"))
                            continue
                        block, _ = mic.read(1280)
                        sound["level"] = min(1, np.sqrt(np.mean(block.astype(float) ** 2)) / 3000)
                        if talk.is_set() or wake.predict(block[:, 0])["hey_jarvis"] > .5:
                            talk.clear(); ui.put(("show", "")); ui.put(("state", "Listening"));
                            audio = record(mic)
                            if audio: answer(voice, [{"text": "Do what I say in this audio."}, {"inline_data": {"mime_type": "audio/wav", "data": audio}}], "(spoken)")
                            break
                    if mic.read_available: mic.read(mic.read_available)
                    wake.reset()
        except Exception as e:
            ui.put(("log", f"Microphone problem, retrying: {e}")); time.sleep(5)

ACTIONS = {"one": "talk", "two": "take a screenshot", "three": "what am I holding", "four": "brief me", "five": "play",
    "thumbs up": "volume up", "thumbs down": "volume down", "fist": "stop talking", "rock": "next song", "call": "meeting notes"}

def read_pose(p):
    d = lambda i, j: np.linalg.norm(p[i] - p[j])
    size = d(0, 9)
    up = [bool(d(0, tip) > d(0, tip - 2) * 1.15) for tip in (8, 12, 16, 20)]
    thumb = d(4, 17) > d(2, 17) * 1.25
    if not any(up):
        if thumb and p[4][1] < p[0][1] - size * .9: return "thumbs up"
        if thumb and p[4][1] > p[0][1] + size * .6: return "thumbs down"
        return "fist"
    if up == [True, False, False, False]: return "zoom" if thumb else "one"
    if up == [True, True, False, False]: return "two"
    if up == [True, True, True, False]: return "three"
    if all(up): return "five" if thumb else "four"
    if up == [True, False, False, True]: return "rock"
    if up == [False, False, False, True] and thumb: return "call"
    return ""

def watch():
    try:
        import cv2, mediapipe as mp
        cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
        if not cap.isOpened(): raise RuntimeError("no camera found")
        last, held, trail, pinched = "", 0, [], False
        with mp.solutions.hands.Hands(max_num_hands=2, model_complexity=0, min_detection_confidence=.6) as hands:
            while hand["on"]:
                ok, frame = cap.read()
                if not ok: break
                picture = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                hand["frame"] = picture
                found = hands.process(picture).multi_hand_landmarks
                pose = ""
                if found and len(found) > 1:
                    a, b = found[0].landmark[0], found[1].landmark[0]
                    want = float(np.interp(math.hypot(a.x - b.x, a.y - b.y), [.2, .7], [.55, 1.5]))
                    hand["zoom"] += (want - hand["zoom"]) * .3
                elif found:
                    h, w = picture.shape[:2]
                    p = np.array([(m.x * w, m.y * h) for m in found[0].landmark])
                    pose = read_pose(p)
                    if hand.get("test"):
                        for x, y in p.astype(int): cv2.circle(picture, (int(x), int(y)), 5, (255, 180, 60), -1)
                    elif hand.get("mouse") and pose in ("one", "zoom"):
                        u = ctypes.windll.user32
                        sx = float(np.interp(1 - p[8][0] / w, [.2, .8], [0, u.GetSystemMetrics(0)]))
                        sy = float(np.interp(p[8][1] / h, [.2, .7], [0, u.GetSystemMetrics(1)]))
                        u.SetCursorPos(int(sx), int(sy))
                        close = np.linalg.norm(p[4] - p[8]) < np.linalg.norm(p[0] - p[9]) * .3
                        if close and not pinched: u.mouse_event(2, 0, 0, 0, 0); u.mouse_event(4, 0, 0, 0, 0)
                        pinched, pose = close, ""
                    if pose == "zoom":
                        want = float(np.interp(np.linalg.norm(p[4] - p[8]) / np.linalg.norm(p[0] - p[9]), [.3, 1.4], [.55, 1.5]))
                        hand["zoom"] += (want - hand["zoom"]) * .3
                    if pose == "five" and not hand.get("test"):
                        now = time.time()
                        trail = [(t, x) for t, x in trail if now - t < .5] + [(now, p[0][0] / w)]
                        move = trail[-1][1] - trail[0][1]
                        if abs(move) > .25:
                            forward = move < 0
                            if hand.get("slides"): press("right" if forward else "left")
                            else: quick("next song" if forward else "previous song")
                            trail, pose = [], ""
                            time.sleep(.6)
                    else: trail = []
                if hand.get("test") and pose != last: ui.put(("state", "Seen: " + (pose or "nothing")))
                held = held + 1 if pose == last else 0
                last = pose
                repeat = pose.startswith("thumbs") and held % 12 == 9
                if pose in ACTIONS and not hand.get("test") and (held == 9 or repeat): ui.put(("gesture", pose))
                time.sleep(.04)
        cap.release()
    except Exception as e: ui.put(("log", f"Camera: {e}"))
    hand["on"] = False
    hand["frame"] = None

def gesture(pose):
    action = ACTIONS[pose]
    write(f"Gesture {pose}: {action}")
    if action == "talk": talk.set()
    elif action == "stop talking": hush.set()
    elif action == "meeting notes": announce.put(quick("stop meeting notes" if meeting.is_set() else "start meeting notes"))
    elif action in ("brief me", "what am I holding"): typed.put(action)
    else: quick(action)

def gestures():
    hand["on"] = not hand["on"]
    if hand["on"]: threading.Thread(target=watch, daemon=True).start()
    ui.put(("log", "Gestures on. 1 talk, 2 screenshot, 3 look at it, 4 brief me, 5 play or pause, thumbs for volume, fist stop, rock next song, call sign meeting notes, L shape zoom." if hand["on"] else "Gestures off."))

root = tk.Tk(); root.title("Jarvis"); root.geometry("980x620"); root.minsize(760, 520)
view = {"zoom": 1.0, "energy": 0.0, "last": time.time(), "active": time.time(), "check": 0, "status": "Starting"}
W, chat = {}, []
rgb = lambda c: tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))

def set_key():
    k = simpledialog.askstring("Google AI key", "Paste your key from aistudio.google.com:", show="*")
    if k: cfg["key"] = k.strip(); save()

def write(text):
    chat.append(text); del chat[:-100]
    W["log"].insert("end", text + "\n\n"); W["log"].see("end")

def add_item(kind, when, text):
    when, text = when.strip(), text.strip()
    if not text: return
    try:
        if re.fullmatch(r"\d{1,2}:\d{2}", when):
            d = datetime.datetime.combine(datetime.date.today(), datetime.datetime.strptime(when, "%H:%M").time())
            if d < datetime.datetime.now(): d += datetime.timedelta(days=1)
            when = f"{d:%Y-%m-%d %H:%M}"
        elif when: when = f"{datetime.datetime.strptime(when, '%Y-%m-%d %H:%M'):%Y-%m-%d %H:%M}"
    except ValueError: return write("Time must look like 17:30 or 2027-01-05 17:30.")
    cfg["items"].append({"kind": kind.strip().title(), "when": when, "text": text, "done": False}); save(); refresh()

def refresh():
    W["list"].delete(0, "end")
    for i in cfg["items"]: W["list"].insert("end", f"{'✓' if i['done'] else '•'}  {i['kind']}: {i['text']}   {i['when']}")

def build():
    for child in root.winfo_children():
        if not isinstance(child, tk.Toplevel): child.destroy()
    bg, panel, accent = THEMES[cfg["theme"]]
    root.configure(bg=bg)
    style = ttk.Style(); style.theme_use("clam")
    style.configure("TNotebook", background=bg, borderwidth=0)
    style.configure("TNotebook.Tab", background=panel, foreground="white", padding=(10, 8), font=("Bahnschrift", 11))
    style.map("TNotebook.Tab", background=[("selected", accent)], foreground=[("selected", "black")])
    button = lambda p, t, c: tk.Button(p, text=t, command=c, bg=panel, fg="white", activebackground=accent, relief="flat", padx=12, pady=4, cursor="hand2")
    field = lambda p, **k: tk.Entry(p, bg=panel, fg="white", insertbackground="white", font=("Segoe UI", 12), relief="flat", highlightthickness=1, highlightbackground=accent, **k)
    left = tk.Frame(root, bg=bg); left.pack(side="left", padx=8)
    tk.Label(left, text="J A R V I S", font=("Bahnschrift", 24, "bold"), fg=accent, bg=bg).pack()
    W["orb"] = tk.Label(left, bg=bg, bd=0); W["orb"].pack()
    W["camera"] = tk.Label(left, bg=bg, bd=0); W["camera"].pack()
    W["state"] = tk.Label(left, text=view["status"], font=("Bahnschrift", 13), fg=accent, bg=bg); W["state"].pack()
    row = tk.Frame(left, bg=bg); row.pack(pady=6)
    for t, c in (("Talk", talk.set), ("Stop", hush.set), ("Gestures", gestures)): button(row, t, c).pack(side="left", padx=3)
    tabs = ttk.Notebook(root); tabs.pack(side="left", fill="both", expand=True, padx=8, pady=8)
    pages = {}
    for name in ("Home", "Chat", "Modes", "Planner", "Commands", "Settings"):
        pages[name] = tk.Frame(tabs, bg=bg); tabs.add(pages[name], text=name)
    W["tabs"] = tabs
    page = pages["Home"]
    W["clock"] = tk.Label(page, font=("Bahnschrift", 48), fg=accent, bg=bg); W["clock"].pack(pady=(30, 0))
    W["summary"] = tk.Label(page, font=("Segoe UI", 13), fg="white", bg=bg, justify="center", wraplength=480); W["summary"].pack(pady=12)
    grid = tk.Frame(page, bg=bg); grid.pack()
    for n, (t, c) in enumerate((("Brief me", "brief me"), ("Weather", "weather"), ("News", "news"), ("My plan", "my plan"), ("Screenshot", "take a screenshot"), ("Gesture test", "gesture test"))):
        button(grid, t, lambda c=c: typed.put(c)).grid(row=n // 3, column=n % 3, padx=5, pady=5, sticky="ew")
    page = pages["Modes"]
    for name, info in MODES.items():
        card = tk.Frame(page, bg=panel); card.pack(fill="x", pady=4, padx=4)
        button(card, "✓ " + name if cfg["mode"] == name else name, lambda n=name: set_mode(n)).pack(side="left", padx=8, pady=8)
        tk.Label(card, text=info[3], bg=panel, fg="white").pack(side="left")
    page = pages["Commands"]
    every = sorted([*SITES, *HOTKEYS, *TOOLS, *PANELS, *PAGES, *KEYS, "timer 5 minutes", "focus 25 minutes", "start stopwatch", "calculate 45 x 12", "brief me", "my plan", "read my notes", "take a screenshot", "take a photo", "new password", "convert 5 km", "motivate me", "quiet on", "start meeting notes", "export planner", "mouse on", "slide mode on", "gesture test", "study mode", "focus mode"])
    tk.Label(page, text="Double-click a command to run it. Keyboard actions work best by voice.", bg=bg, fg="#aaaaaa").pack(anchor="w")
    listing = tk.Listbox(page, bg=panel, fg="white", font=("Segoe UI", 12), relief="flat", selectbackground=accent); listing.pack(fill="both", expand=True)
    for c in every: listing.insert("end", c)
    listing.bind("<Double-Button-1>", lambda e: listing.curselection() and typed.put(listing.get(listing.curselection()[0])))
    page = pages["Chat"]
    bar = tk.Frame(page, bg=bg); bar.pack(side="bottom", fill="x", pady=6)
    entry = field(bar); entry.pack(side="left", fill="x", expand=True, ipady=8)
    def send(e=None):
        if entry.get().strip(): typed.put(entry.get().strip()); entry.delete(0, "end")
    entry.bind("<Return>", send); button(bar, "Send", send).pack(side="left", padx=4)
    def attach():
        path = filedialog.askopenfilename(filetypes=[("PDF or picture", "*.pdf *.png *.jpg *.jpeg")])
        attached.clear()
        if not path: return
        if os.path.getsize(path) > 10e6: return write("That file is over 10 MB.")
        kind = {"pdf": "application/pdf", "png": "image/png"}.get(path.rsplit(".", 1)[-1].lower(), "image/jpeg")
        with open(path, "rb") as f: attached.append({"inline_data": {"mime_type": kind, "data": base64.b64encode(f.read()).decode()}})
        write("Attached " + os.path.basename(path) + ". Ask me about it. Press Attach and cancel to remove it.")
    button(bar, "Attach", attach).pack(side="left")
    W["log"] = tk.Text(page, bg=panel, fg="white", font=("Segoe UI", 12), wrap="word", relief="flat", padx=12, pady=8, height=5)
    W["log"].pack(fill="both", expand=True)
    for line in chat: W["log"].insert("end", line + "\n\n")
    page = pages["Planner"]
    form = tk.Frame(page, bg=bg); form.pack(fill="x", pady=6)
    kind = ttk.Combobox(form, values=["Task", "Homework", "Reminder", "Alarm"], state="readonly", width=10); kind.set("Task"); kind.pack(side="left")
    what = field(form); what.pack(side="left", fill="x", expand=True, padx=4)
    when = field(form, width=16); when.pack(side="left")
    button(form, "Add", lambda: (add_item(kind.get(), when.get(), what.get()), what.delete(0, "end"))).pack(side="left", padx=4)
    tk.Label(page, text="Time is optional: 17:30 or 2027-01-05 17:30", bg=bg, fg="#aaaaaa").pack(anchor="w")
    W["list"] = tk.Listbox(page, bg=panel, fg="white", font=("Segoe UI", 12), relief="flat", selectbackground=accent, selectforeground="black")
    W["list"].pack(fill="both", expand=True, pady=6)
    def change(delete):
        for n in W["list"].curselection():
            if delete: cfg["items"].pop(n)
            else: cfg["items"][n]["done"] = not cfg["items"][n]["done"]
        save(); refresh()
    row = tk.Frame(page, bg=bg); row.pack()
    button(row, "Done", lambda: change(False)).pack(side="left", padx=4); button(row, "Delete", lambda: change(True)).pack(side="left", padx=4)
    refresh()
    page = pages["Settings"]
    def setting(r, label, widget):
        tk.Label(page, text=label, bg=bg, fg="white").grid(row=r, column=0, sticky="w", padx=8, pady=4); widget.grid(row=r, column=1, sticky="ew")
    page.columnconfigure(1, weight=1)
    boxes = {}
    for r, (key, label, values) in enumerate((("theme", "App design", list(THEMES)), ("orb", "Orb design", list(ORBS)), ("icon", "Window icon", list(ORBS)))):
        boxes[key] = ttk.Combobox(page, values=values, state="readonly"); boxes[key].set(cfg[key]); setting(r, label, boxes[key])
    city = field(page); city.insert(0, cfg["city"]); setting(3, "City for weather", city)
    for r, (key, label, low, high) in enumerate((("speed", "Voice speed", -4, 4), ("dim", "Floating orb brightness", 30, 100), ("hide", "Hide orb after (minutes, 0 = never)", 0, 10)), 4):
        boxes[key] = tk.Scale(page, from_=low, to=high, orient="horizontal", bg=bg, fg="white", highlightthickness=0); boxes[key].set(cfg[key]); setting(r, label, boxes[key])
    checks = {}
    for r, (key, label) in enumerate((("auto", "Start with Windows"), ("brief", "News and weather once a day")), 7):
        checks[key] = tk.BooleanVar(value=cfg[key]); setting(r, label, tk.Checkbutton(page, variable=checks[key], bg=bg, selectcolor=panel))
    def apply():
        for k, w in boxes.items(): cfg[k] = w.get()
        for k, v in checks.items(): cfg[k] = v.get()
        cfg["city"] = city.get().strip(); save(); toggle(); root.after(10, build)
    def memory(wipe):
        if wipe or not os.path.exists(MEMORY):
            with open(MEMORY, "w", encoding="utf-8") as f: f.write("")
        if not wipe: os.startfile(MEMORY)
    boxes["voice"] = ttk.Combobox(page, values=list(VOICES), state="readonly"); boxes["voice"].set(cfg["voice"]); setting(9, "Voice", boxes["voice"])
    row = tk.Frame(page, bg=bg); row.grid(row=10, column=0, columnspan=2, pady=10)
    for t, c in (("Save", apply), ("AI key", set_key), ("Edit memory", lambda: memory(False)), ("Wipe memory", lambda: memory(True)), ("Quit Jarvis", root.destroy)):
        button(row, t, c).pack(side="left", padx=3)
    tint, flare, order = ORBS[cfg["icon"]]
    W["icon"] = ImageTk.PhotoImage(render(1, 1, .3, 256, tint, flare, rgb(bg), order)); root.iconphoto(True, W["icon"])

def toggle():
    if getattr(sys, "frozen", False): autostart(cfg["auto"])

KEY = "#010203"
orb = tk.Toplevel(root); orb.overrideredirect(True); orb.attributes("-topmost", True)
orb.attributes("-transparentcolor", KEY); orb.attributes("-alpha", .92); orb.configure(bg=KEY)
orb.geometry(f"260x290+{root.winfo_screenwidth() - 290}+{root.winfo_screenheight() - 360}")
face = tk.Label(orb, bg=KEY, bd=0); face.pack()
def dismiss():
    hush.set(); orb.withdraw()
tk.Button(orb, text="✕  dismiss", command=dismiss, bg="#141414", fg="#999999", relief="flat", bd=0, padx=10, cursor="hand2").pack()
face.bind("<Double-Button-1>", lambda e: (orb.withdraw(), root.deiconify(), root.lift()))
root.protocol("WM_DELETE_WINDOW", root.withdraw)

def animate():
    now = time.time()
    try:
        if all(ctypes.windll.user32.GetAsyncKeyState(k) & 0x8000 for k in (0x11, 0x12, 0x4A)): talk.set()
    except AttributeError: pass
    if now - view["last"] > 60: greet.set()
    view["last"] = now
    while not ui.empty():
        kind, value = ui.get()
        view["active"] = now if kind != "state" or value != "Say: Hey Jarvis" else view["active"]
        if kind == "log": write(value)
        elif kind == "state": view["status"] = value; W["state"].config(text=value)
        elif kind == "add": add_item(*value)
        elif kind == "gesture": gesture(value)
        elif kind == "camera":
            if not hand["on"]: gestures()
        elif kind == "rebuild":
            tab = W["tabs"].index("current"); build(); W["tabs"].select(tab)
            if value == "Movie": orb.withdraw()
        elif kind == "clear": W["log"].delete("1.0", "end")
        elif kind == "save": save()
        elif root.state() == "normal": root.lift()
        else: orb.deiconify()
    if now - view["check"] > 1:
        view["check"] = now
        W["clock"].config(text=f"{datetime.datetime.now():%H:%M}")
        left = sum(not i["done"] for i in cfg["items"])
        W["summary"].config(text=f"{datetime.datetime.now():%A, %d %B}\n{cfg['mode']} mode  ·  {left} open items in your planner")
        for i in cfg["items"]:
            if i["when"] and not i["done"] and not i.get("told") and i["when"] <= f"{datetime.datetime.now():%Y-%m-%d %H:%M}":
                i["told"] = True; save()
                if quiet.is_set() and i["kind"] != "Alarm": write(f"{i['kind']}: {i['text']}")
                else: root.bell(); announce.put(f"{i['kind']}: {i['text']}")
    if cfg["hide"] and orb.state() == "normal" and now - view["active"] > cfg["hide"] * 60: orb.withdraw()
    floating = orb.state() == "normal"
    if floating or root.state() == "normal":
        mode = view["status"]
        target = .65 + .35 * math.sin(now * 11) if mode == "Speaking" else .45 if mode == "Thinking" else sound["level"]
        view["energy"] += (target - view["energy"]) * .25
        view["zoom"] += ((hand["zoom"] if hand["on"] else 1) - view["zoom"]) * .2
        tint, flare, order = ORBS[cfg["orb"]]
        bg = (0, 0, 0) if floating else rgb(THEMES[cfg["theme"]][0])
        picture = render(now % 1000, view["zoom"], view["energy"], 360, tint, flare, bg, order)
        if floating:
            small = np.array(picture.resize((260, 260)))
            faint = small.max(2) < 60
            small = (small * (cfg["dim"] / 100)).astype(np.uint8); small[faint] = (1, 2, 3)
            label, picture = face, Image.fromarray(small)
        else: label, picture = W["orb"], picture.resize((300, 300))
        photo = ImageTk.PhotoImage(picture); label.config(image=photo); label.image = photo
    if root.state() == "normal":
        if hand.get("show") and hand.get("frame") is not None:
            shot = ImageTk.PhotoImage(Image.fromarray(hand["frame"][:, ::-1]).resize((160, 120)))
            W["camera"].config(image=shot); W["camera"].image = shot
        else: W["camera"].config(image=""); W["camera"].image = None
    root.after(40, animate)

build(); toggle()
if cfg.get("key"): root.withdraw()
else: orb.withdraw(); root.after(500, set_key)
threading.Thread(target=brain, daemon=True).start()
animate(); root.mainloop()
