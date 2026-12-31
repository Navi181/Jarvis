import base64, io, json, math, os, queue, sys, threading, time, wave, webbrowser, subprocess, datetime, winreg
import tkinter as tk
from tkinter import simpledialog
import numpy as np, requests, sounddevice as sd, pythoncom, win32com.client
from openwakeword.model import Model
from PIL import Image, ImageFilter, ImageTk

MODEL = "gemini-3.5-flash-lite"
CFG = os.path.join(os.environ["APPDATA"], "jarvis.json")
APPS = {"notepad": "notepad", "calculator": "calc", "explorer": "explorer", "settings": "start ms-settings:", "paint": "mspaint"}
cfg = json.load(open(CFG)) if os.path.exists(CFG) else {}
ui, typed, history = queue.Queue(), queue.Queue(), []
talk, hush, greet = threading.Event(), threading.Event(), threading.Event()
hand = {"zoom": 1.0, "on": False}
sound = {"level": 0.0}

N = 14000
_i = np.arange(N) + .5
_y = 1 - 2 * _i / N
_a = _i * 2.39996
P = np.stack([np.cos(_a) * np.sqrt(1 - _y * _y), _y, np.sin(_a) * np.sqrt(1 - _y * _y)], 1)
SEED = np.random.default_rng(3).random((500, 3))

def render(t, zoom, energy, size=440):
    x, y, z = P.T
    flame = np.sin(5 * x + t * 2.1) * np.sin(6 * y - t * 2.7) * np.sin(5 * z + t * 1.6)
    r = 1 + (.17 + .28 * energy) * np.clip(flame, 0, 1) ** .9 + .05 * flame + .025 * np.sin(t * 1.8)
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
    rgb = np.stack([v * 370, v ** 1.55 * 210, v ** 3 * 120], 2) + np.array([8, 4, 6])
    return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8))

def save():
    with open(CFG, "w") as f: json.dump(cfg, f)

def autostart(on):
    key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE)
    if on: winreg.SetValueEx(key, "Jarvis", 0, winreg.REG_SZ, f'"{sys.executable}"')
    else:
        try: winreg.DeleteValue(key, "Jarvis")
        except FileNotFoundError: pass

def say(voice, text):
    ui.put(("log", "Jarvis: " + text)); ui.put(("state", "Speaking"))
    try:
        hush.clear(); voice.Speak(text.replace("*", ""), 1)
        while not voice.WaitUntilDone(80):
            if hush.is_set(): voice.Speak("", 3); break
    except Exception: ui.put(("log", "(No voice for this language on your laptop.)"))

def ask(parts):
    system = ("You are Jarvis, a calm professional assistant. Reply in the user's language (English or Kannada), "
              "in at most three short sentences unless asked for detail. If asked to open a website, end with a line "
              f"OPEN: https://address . To open an app, end with OPEN: name, only from {list(APPS)}. Now: {datetime.datetime.now()}")
    r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",
        headers={"x-goog-api-key": cfg.get("key", "")}, timeout=30,
        json={"system_instruction": {"parts": [{"text": system}]}, "contents": history + [{"role": "user", "parts": parts}]})
    if not r.ok: raise RuntimeError(r.json().get("error", {}).get("message", r.status_code))
    return "".join(p.get("text", "") for p in r.json()["candidates"][0]["content"]["parts"])

def record(stream):
    frames, quiet, heard, start = [], 0, False, time.time()
    floor = cfg.get("silence", 350)
    while time.time() - start < 20:
        block, _ = stream.read(1280)
        frames.append(block.copy())
        rms = np.sqrt(np.mean(block.astype(float) ** 2))
        sound["level"] = min(1.0, rms / 3000)
        loud = rms > floor
        heard = heard or loud
        quiet = 0 if loud else quiet + 0.08
        if (heard and quiet > 1.4) or (not heard and quiet > 5): break
    if not heard: return None
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(np.concatenate(frames).tobytes())
    return base64.b64encode(out.getvalue()).decode()

def answer(voice, parts, note):
    ui.put(("state", "Thinking"))
    try:
        reply = ask(parts)
        lines = []
        for line in reply.splitlines():
            if line.startswith("OPEN:"):
                target = line[5:].strip()
                if target.startswith("https://"): webbrowser.open(target)
                elif target in APPS: subprocess.Popen(APPS[target], shell=True)
            else: lines.append(line)
        text = " ".join(lines).strip() or "Done."
        history.extend([{"role": "user", "parts": [{"text": note}]}, {"role": "model", "parts": [{"text": text}]}])
        del history[:-8]
        say(voice, text)
    except Exception as e: ui.put(("log", f"Problem: {e}"))

def brain():
    pythoncom.CoInitialize()
    voice = win32com.client.Dispatch("SAPI.SpVoice")
    for v in voice.GetVoices():
        if any(n in v.GetDescription() for n in ("George", "Ryan", "Daniel")): voice.Voice = v
    try:
        wake = Model(wakeword_models=["hey_jarvis"], inference_framework="onnx")
        def hello():
            hour = datetime.datetime.now().hour
            ui.put(("show", ""))
            say(voice, f"Hey there, good {'morning' if hour < 12 else 'afternoon' if hour < 17 else 'evening'}.")
        hello()
        with sd.InputStream(samplerate=16000, channels=1, dtype="int16") as mic:
            while True:
                ui.put(("state", "Say: Hey Jarvis"))
                while True:
                    if greet.is_set(): greet.clear(); hello(); mic.read(mic.read_available); break
                    if not typed.empty():
                        q = typed.get(); ui.put(("log", "You: " + q)); answer(voice, [{"text": q}], q); break
                    block, _ = mic.read(1280)
                    sound["level"] = min(1.0, np.sqrt(np.mean(block.astype(float) ** 2)) / 3000)
                    if talk.is_set() or wake.predict(block[:, 0])["hey_jarvis"] > 0.5:
                        talk.clear()
                        ui.put(("show", "")); say(voice, "Yes?"); mic.read(mic.read_available)
                        ui.put(("state", "Listening"))
                        audio = record(mic)
                        if audio: answer(voice, [{"text": "Answer what I say in this audio."}, {"inline_data": {"mime_type": "audio/wav", "data": audio}}], "(spoken question)")
                        break
                mic.read(mic.read_available); wake.reset()
    except Exception as e: ui.put(("log", f"Problem: {e}")); ui.put(("state", "Stopped"))

def watch():
    try:
        import cv2, mediapipe as mp
        cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
        if not cap.isOpened(): raise RuntimeError("no camera found")
        last, held = "", 0
        with mp.solutions.hands.Hands(max_num_hands=1, min_detection_confidence=.6) as hands:
            while hand["on"]:
                ok, frame = cap.read()
                if not ok: break
                found = hands.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)).multi_hand_landmarks
                pose = ""
                if found:
                    p = np.array([(m.x, m.y) for m in found[0].landmark])
                    d = lambda i, j: np.linalg.norm(p[i] - p[j])
                    up = [d(0, tip) > d(0, tip - 2) * 1.15 for tip in (8, 12, 16, 20)]
                    if not any(up): pose = "fist"
                    elif up == [True, True, False, False]: pose = "two"
                    else:
                        want = float(np.interp(d(4, 8) / d(0, 9), [.25, 1.4], [.55, 1.5]))
                        hand["zoom"] += (want - hand["zoom"]) * .3
                held = held + 1 if pose == last else 0
                last = pose
                if held == 8 and pose == "fist": hush.set()
                if held == 8 and pose == "two": talk.set()
                time.sleep(.04)
        cap.release()
    except Exception as e: ui.put(("log", f"Gestures: {e}"))
    hand["on"] = False

def gestures():
    hand["on"] = not hand["on"]
    if hand["on"]: threading.Thread(target=watch, daemon=True).start()
    ui.put(("log", "Gestures on. Spread fingers to zoom, fist to silence, two fingers to talk." if hand["on"] else "Gestures off."))

root = tk.Tk(); root.title("Jarvis"); root.configure(bg="#080406"); root.geometry("760x820")
tk.Label(root, text="J A R V I S", font=("Bahnschrift", 30, "bold"), fg="#ffb347", bg="#080406").pack(pady=6)
canvas = tk.Label(root, bg="#080406", bd=0); canvas.pack()
state = tk.Label(root, text="Starting", font=("Bahnschrift", 15), fg="#ff6a3d", bg="#080406"); state.pack()
log = tk.Text(root, height=9, bg="#160b08", fg="#eaf0ff", font=("Segoe UI", 12), wrap="word", relief="flat", padx=12, pady=8)
log.pack(fill="both", expand=True, padx=16, pady=8)
entry = tk.Entry(root, bg="#3a1a0c", fg="white", insertbackground="white", font=("Segoe UI", 14), relief="flat", highlightthickness=2, highlightcolor="#ff7a18", highlightbackground="#6b2f12")
entry.pack(fill="x", padx=16, ipady=10)
entry.bind("<Return>", lambda e: (entry.get().strip() and typed.put(entry.get().strip()), entry.delete(0, "end")))

def set_key():
    k = simpledialog.askstring("Google AI key", "Paste your key from aistudio.google.com:", show="*")
    if k: cfg["key"] = k.strip(); save()

auto = tk.BooleanVar(value=cfg.get("auto", True))
def toggle():
    cfg["auto"] = auto.get(); save()
    if getattr(sys, "frozen", False): autostart(auto.get())

bar = tk.Frame(root, bg="#080406"); bar.pack(pady=8)
tk.Button(bar, text="Gestures", command=gestures, bg="#3a1a0c", fg="white", relief="flat", padx=14).pack(side="left", padx=6)
tk.Button(bar, text="AI key", command=set_key, bg="#3a1a0c", fg="white", relief="flat", padx=14).pack(side="left", padx=6)
tk.Checkbutton(bar, text="Start with Windows", variable=auto, command=toggle, bg="#080406", fg="white", selectcolor="#3a1a0c").pack(side="left")
root.protocol("WM_DELETE_WINDOW", root.withdraw)

KEY = "#010203"
orb = tk.Toplevel(root); orb.overrideredirect(True); orb.attributes("-topmost", True)
orb.attributes("-transparentcolor", KEY); orb.configure(bg=KEY)
orb.geometry(f"320x350+{root.winfo_screenwidth() - 350}+{root.winfo_screenheight() - 420}")
face = tk.Label(orb, bg=KEY, bd=0); face.pack()
def dismiss():
    hush.set(); orb.withdraw()
tk.Button(orb, text="\u2715  dismiss", command=dismiss, bg="#160b08", fg="#b98a6a", activebackground="#3a1a0c",
          activeforeground="white", relief="flat", bd=0, padx=10, font=("Segoe UI", 9), cursor="hand2").pack()
def open_full(event=None):
    orb.withdraw(); root.deiconify(); root.lift()
face.bind("<Double-Button-1>", open_full)
if cfg.get("key"): root.withdraw()
else: orb.withdraw()
tk.Button(bar, text="Quit", command=root.destroy, bg="#3a1a0c", fg="white", relief="flat", padx=14).pack(side="left", padx=6)

view = {"zoom": 1.0, "energy": 0.0, "last": time.time()}
def animate():
    now = time.time()
    if now - view["last"] > 60:
        greet.set()
    view["last"] = now
    while not ui.empty():
        kind, value = ui.get()
        if kind == "log": log.insert("end", value + "\n\n"); log.see("end")
        elif kind == "state": state.config(text=value)
        elif root.state() == "normal": root.lift()
        else: orb.deiconify(); orb.lift()
    if root.state() == "normal" or orb.state() == "normal":
        mode = state.cget("text")
        talking = .65 + .35 * math.sin(time.time() * 11) if mode == "Speaking" else 0
        target = max(talking, sound["level"] if mode != "Speaking" else 0, .45 if mode == "Thinking" else 0)
        view["energy"] += (target - view["energy"]) * .25
        view["zoom"] += ((hand["zoom"] if hand["on"] else 1) - view["zoom"]) * .2
        picture = render(time.time() % 1000, view["zoom"], view["energy"])
        if orb.state() == "normal":
            small = np.array(picture.resize((320, 320)))
            small[small[:, :, 0] < 45] = (1, 2, 3)
            target_label, picture = face, Image.fromarray(small)
        else: target_label = canvas
        photo = ImageTk.PhotoImage(picture)
        target_label.config(image=photo); target_label.image = photo
    root.after(33, animate)

toggle()
threading.Thread(target=brain, daemon=True).start()
if not cfg.get("key"): root.after(500, set_key)
animate(); root.mainloop()
