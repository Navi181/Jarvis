import base64, io, json, math, os, queue, sys, threading, time, wave, webbrowser, subprocess, datetime, winreg
import tkinter as tk
from tkinter import simpledialog
import numpy as np, requests, sounddevice as sd, pythoncom, win32com.client
from openwakeword.model import Model

MODEL = "gemini-3.5-flash-lite"
CFG = os.path.join(os.environ["APPDATA"], "jarvis.json")
APPS = {"notepad": "notepad", "calculator": "calc", "explorer": "explorer", "settings": "start ms-settings:", "paint": "mspaint"}
cfg = json.load(open(CFG)) if os.path.exists(CFG) else {}
ui, typed, history = queue.Queue(), queue.Queue(), []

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
    try: voice.Speak(text.replace("*", ""))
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
        loud = np.sqrt(np.mean(block.astype(float) ** 2)) > floor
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
        hour = datetime.datetime.now().hour
        say(voice, f"Good {'morning' if hour < 12 else 'afternoon' if hour < 17 else 'evening'}. I am online.")
        with sd.InputStream(samplerate=16000, channels=1, dtype="int16") as mic:
            while True:
                ui.put(("state", "Say: Hey Jarvis"))
                while True:
                    if not typed.empty():
                        q = typed.get(); ui.put(("log", "You: " + q)); answer(voice, [{"text": q}], q); break
                    block, _ = mic.read(1280)
                    if wake.predict(block[:, 0])["hey_jarvis"] > 0.5:
                        ui.put(("show", "")); say(voice, "Yes?"); mic.read(mic.read_available)
                        ui.put(("state", "Listening"))
                        audio = record(mic)
                        if audio: answer(voice, [{"text": "Answer what I say in this audio."}, {"inline_data": {"mime_type": "audio/wav", "data": audio}}], "(spoken question)")
                        break
                mic.read(mic.read_available); wake.reset()
    except Exception as e: ui.put(("log", f"Problem: {e}")); ui.put(("state", "Stopped"))

root = tk.Tk(); root.title("Jarvis"); root.configure(bg="#03040c"); root.geometry("760x820")
tk.Label(root, text="J A R V I S", font=("Bahnschrift", 30, "bold"), fg="#6fe7ff", bg="#03040c").pack(pady=6)
canvas = tk.Canvas(root, width=440, height=400, bg="#03040c", highlightthickness=0); canvas.pack()
state = tk.Label(root, text="Starting", font=("Bahnschrift", 15), fg="#ff8ad8", bg="#03040c"); state.pack()
log = tk.Text(root, height=9, bg="#0b0e24", fg="#eaf0ff", font=("Segoe UI", 12), wrap="word", relief="flat", padx=12, pady=8)
log.pack(fill="both", expand=True, padx=16, pady=8)
entry = tk.Entry(root, bg="#161a45", fg="white", insertbackground="white", font=("Segoe UI", 14), relief="flat", highlightthickness=2, highlightcolor="#8a5cff", highlightbackground="#33408c")
entry.pack(fill="x", padx=16, ipady=10)
entry.bind("<Return>", lambda e: (entry.get().strip() and typed.put(entry.get().strip()), entry.delete(0, "end")))

def set_key():
    k = simpledialog.askstring("Google AI key", "Paste your key from aistudio.google.com:", show="*")
    if k: cfg["key"] = k.strip(); save()

auto = tk.BooleanVar(value=cfg.get("auto", True))
def toggle():
    cfg["auto"] = auto.get(); save()
    if getattr(sys, "frozen", False): autostart(auto.get())

bar = tk.Frame(root, bg="#03040c"); bar.pack(pady=8)
tk.Button(bar, text="AI key", command=set_key, bg="#161a45", fg="white", relief="flat", padx=14).pack(side="left", padx=6)
tk.Checkbutton(bar, text="Start with Windows", variable=auto, command=toggle, bg="#03040c", fg="white", selectcolor="#161a45").pack(side="left")
root.protocol("WM_DELETE_WINDOW", root.iconify)
tk.Button(bar, text="Quit", command=root.destroy, bg="#161a45", fg="white", relief="flat", padx=14).pack(side="left", padx=6)

dots = [canvas.create_oval(0, 0, 0, 0, width=0) for _ in range(420)]
def animate():
    while not ui.empty():
        kind, value = ui.get()
        if kind == "log": log.insert("end", value + "\n\n"); log.see("end")
        elif kind == "state": state.config(text=value)
        else: root.deiconify(); root.lift()
    mode, t = state.cget("text"), time.time()
    fast = 3 if mode in ("Speaking", "Listening", "Thinking") else 1
    for i, d in enumerate(dots):
        u = i / len(dots) * 2 * math.pi
        k = 2 + math.cos(3 * u)
        x, y, z = k * math.cos(2 * u) / 3, k * math.sin(2 * u) / 3, math.sin(3 * u) / 2
        a = t * 0.5
        x, z = x * math.cos(a) - z * math.sin(a), x * math.sin(a) + z * math.cos(a)
        r = 3 + 2.5 * z + (2 * math.sin(t * 6 * fast + i / 6) if fast > 1 else 0)
        px, py = 220 + x * 170, 200 + y * 170
        canvas.coords(d, px - r, py - r, px + r, py + r)
        canvas.itemconfig(d, fill=("#6fe7ff", "#5aa8ff", "#8a5cff", "#ff8ad8")[int((math.sin(u + t) + 1) * 1.99)])
    root.after(40, animate)

toggle()
threading.Thread(target=brain, daemon=True).start()
if not cfg.get("key"): root.after(500, set_key)
animate(); root.mainloop()
