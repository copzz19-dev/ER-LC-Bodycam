"""
Axon Body 3 bodycam recorder for Roblox (Windows)

F9 once  -> plays start sound, begins recording your screen with the Axon overlay
F9 again -> plays stop sound, saves the video to Videos/AxonBodycam

Install:   pip install mss opencv-python numpy keyboard pillow
Run:       python axon_bodycam.py      (leave the window open while you play)

Optional files next to this script:
  start.wav      your "Axon Body 3 starting to record" sound
  stop.wav       your stop sound
  axon_logo.png  your own Axon logo (transparent PNG) to replace the drawn one
"""
import datetime
import os
import threading
import time
import winsound

import cv2
import keyboard
import mss
import numpy as np
from PIL import Image, ImageDraw, ImageFont

# ---------------- SETTINGS ----------------
HOTKEY = "f9"                 # Roblox uses F9 for its dev console; change to "f8" if it bugs you
SERIAL = "X81517606"
MODEL = "AXON BODY 3"
FPS = 30
MONITOR = 1                   # 1 = main monitor
SAVE_DIR = os.path.join(os.path.expanduser("~"), "Videos", "AxonBodycam")
HERE = os.path.dirname(os.path.abspath(__file__))
# ------------------------------------------

os.makedirs(SAVE_DIR, exist_ok=True)
recording = False
lock = threading.Lock()
worker = None


def play_sound(kind):
    """Plays start.wav / stop.wav if present, otherwise Axon-style beeps."""
    def run():
        path = os.path.join(HERE, f"{kind}.wav")
        if os.path.exists(path):
            winsound.PlaySound(path, winsound.SND_FILENAME)
        elif kind == "start":
            winsound.Beep(1200, 150)
            winsound.Beep(1200, 150)
            winsound.Beep(1600, 300)
        else:
            winsound.Beep(1600, 150)
            winsound.Beep(1000, 300)
    threading.Thread(target=run, daemon=True).start()


def load_font(size):
    for name in ("consolab.ttf", "consola.ttf", "courbd.ttf", "cour.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def draw_logo(img, x, y, size):
    """Yellow Axon-style triangle with a dark swirl (or your axon_logo.png)."""
    custom = os.path.join(HERE, "axon_logo.png")
    if os.path.exists(custom):
        logo = Image.open(custom).convert("RGBA").resize((size, size))
        img.alpha_composite(logo, (x, y))
        return
    d = ImageDraw.Draw(img)
    yellow = (232, 192, 28, 255)
    dark = (30, 28, 20, 255)
    pts = [(x + size / 2, y), (x + size, y + size * 0.9), (x, y + size * 0.9)]
    d.polygon(pts, fill=yellow)
    w = max(2, size // 12)
    cx, cy = x + size / 2, y + size * 0.62
    r = size * 0.22
    d.arc([cx - r, cy - r, cx + r, cy + r], 200, 20, fill=dark, width=w)
    d.arc([cx - r * 0.5, cy - r * 0.5, cx + r * 0.5, cy + r * 0.5], 20, 200, fill=dark, width=w)


def build_overlay(w, h):
    """Top strip with timestamp, model/serial and logo. Returns (bgr, alpha, strip_h)."""
    strip_h = int(h * 0.22)
    img = Image.new("RGBA", (w, strip_h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    font = load_font(max(14, int(h * 0.04)))
    stamp = datetime.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z")
    margin = int(w * 0.03)
    line_h = int(h * 0.05)
    for i, text in enumerate((stamp, f"{MODEL} {SERIAL}")):
        d.text((margin, margin // 2 + i * line_h), text, font=font,
               fill=(255, 255, 255, 255), stroke_width=1, stroke_fill=(0, 0, 0, 255))
    logo = int(h * 0.09)
    draw_logo(img, w - margin - logo, margin // 2, logo)
    arr = np.array(img)
    bgr = arr[:, :, [2, 1, 0]].astype(np.uint16)
    alpha = arr[:, :, 3:4].astype(np.uint16)
    return bgr, alpha, strip_h


def record_loop(filename):
    with mss.mss() as sct:
        mon = sct.monitors[MONITOR]
        w, h = mon["width"], mon["height"]
        writer = cv2.VideoWriter(filename, cv2.VideoWriter_fourcc(*"mp4v"), FPS, (w, h))
        overlay, last_sec = None, None
        start = time.time()
        written = 0
        while recording:
            frame = np.array(sct.grab(mon))[:, :, :3]
            sec = int(time.time())
            if sec != last_sec:                      # timestamp only changes once a second
                overlay = build_overlay(w, h)
                last_sec = sec
            bgr, alpha, sh = overlay
            region = frame[:sh].astype(np.uint16)
            frame[:sh] = ((region * (255 - alpha) + bgr * alpha) // 255).astype(np.uint8)
            due = int((time.time() - start) * FPS) - written
            for _ in range(max(1, due)):             # keep video speed true if capture lags
                writer.write(frame)
                written += 1
            time.sleep(max(0, (written / FPS) - (time.time() - start)))
        writer.release()
    print(f"Saved: {filename}")


def toggle():
    global recording, worker
    with lock:
        if not recording:
            stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            name = os.path.join(SAVE_DIR, f"{MODEL.replace(' ', '_')}_{SERIAL}_{stamp}.mp4")
            play_sound("start")
            recording = True
            worker = threading.Thread(target=record_loop, args=(name,), daemon=True)
            worker.start()
            print("● Recording started")
        else:
            recording = False
            play_sound("stop")
            print("■ Stopping, saving...")
            if worker:
                worker.join()


keyboard.add_hotkey(HOTKEY, toggle)
print(f"Axon Body 3 ready. Press {HOTKEY.upper()} to start/stop. Videos save to:\n{SAVE_DIR}")
print("Press Ctrl+C in this window to quit.")
try:
    keyboard.wait()
except KeyboardInterrupt:
    if recording:
        toggle()
