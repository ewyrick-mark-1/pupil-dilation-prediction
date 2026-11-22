"""In-headset start panel: pick an audio file and a session length, then Start.

Pure layout + click logic + Pillow rendering; vr.py shows the image as a SteamVR overlay.
"""
from dataclasses import dataclass

from PIL import Image, ImageDraw, ImageFont

W, H = 1024, 768
PRESETS = (10, 20, 30)
MIN_MINUTES, MAX_MINUTES = 5, 180
MAX_FILES = 8
ROW_H = 56

BG, FG, BTN, HI, WARN = (30, 30, 30), (230, 230, 230), (60, 60, 60), (70, 110, 170), (230, 170, 60)


@dataclass(frozen=True)
class Button:
    x: int
    y: int
    w: int
    h: int
    action: str
    arg: object = None

    def contains(self, px, py):
        return self.x <= px < self.x + self.w and self.y <= py < self.y + self.h


def _font(size):
    return ImageFont.load_default(size=size)


class Selector:
    def __init__(self, files, minutes=20):
        self.files = list(files)[:MAX_FILES]
        self.selected = 0 if self.files else None
        self.minutes = minutes
        self.warning = ""

    def buttons(self):
        bs = [Button(40, 90 + i * ROW_H, 944, ROW_H - 8, "file", i) for i in range(len(self.files))]
        bs += [Button(40 + j * 140, 580, 120, 64, "minutes", m) for j, m in enumerate(PRESETS)]
        bs += [Button(480, 580, 80, 64, "adjust", -5), Button(700, 580, 80, 64, "adjust", 5)]
        bs.append(Button(744, 670, 240, 72, "start"))
        return bs

    def click(self, x, y) -> bool:
        for b in self.buttons():
            if not b.contains(x, y):
                continue
            if b.action == "file":
                self.selected = b.arg
            elif b.action == "minutes":
                self.minutes = b.arg
            elif b.action == "adjust":
                self.minutes = max(MIN_MINUTES, min(MAX_MINUTES, self.minutes + b.arg))
            elif b.action == "start":
                return self.selected is not None
            return False
        return False

    def render(self):
        img = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(img)
        f = _font(28)
        title = "Choose audio" if self.files else "No audio files in rig/stimuli/"
        d.text((40, 30), title, font=_font(36), fill=FG)
        for b in self.buttons():
            if b.action == "file":
                on, label = b.arg == self.selected, self.files[b.arg]
            elif b.action == "minutes":
                on, label = b.arg == self.minutes, f"{b.arg} min"
            elif b.action == "adjust":
                on, label = False, f"{b.arg:+d}"
            else:
                on, label = self.selected is not None, "Start"
            d.rounded_rectangle((b.x, b.y, b.x + b.w, b.y + b.h), radius=8, fill=HI if on else BTN)
            d.text((b.x + 16, b.y + b.h // 2), label, font=f, fill=FG, anchor="lm")
        d.text((40, 545), "Session length", font=f, fill=FG, anchor="lm")
        d.text((630, 612), f"{self.minutes} min", font=f, fill=FG, anchor="mm")
        if self.warning:
            d.text((40, 706), self.warning, font=f, fill=WARN, anchor="lm")
        return img


def render_message(text):
    img = Image.new("RGB", (W, 300), BG)
    ImageDraw.Draw(img).text((W // 2, 150), text, font=_font(36), fill=FG, anchor="mm")
    return img
