"""In-headset start panel: pick an audio file and a session length, then Start.

Pure layout + click logic + Pillow rendering; vr.py shows the image as a SteamVR overlay.
"""
from dataclasses import dataclass

from PIL import Image, ImageDraw, ImageFont

W, H = 1024, 768
PRESETS = (10, 20, 30)
MIN_MINUTES, MAX_MINUTES = 5, 180
PAGE_SIZE = 8
MARK_R, MARK_W = 9, 36   # status marker radius, and the label indent it reserves
ELLIPSIS = "…"
ROW_H = 56
PREV_X, NEXT_X, PAGE_BTN_W = 680, 920, 64   # page buttons; the "page n/m" text sits between them
INFO_W = 688                                 # width left of Start for the selected-file and warning lines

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


def _fit(d, text, font, max_w):
    """Truncate text with an ellipsis so it renders within max_w pixels."""
    if d.textlength(text, font=font) <= max_w:
        return text
    while text and d.textlength(text + ELLIPSIS, font=font) > max_w:
        text = text[:-1]
    return text + ELLIPSIS


class Selector:
    def __init__(self, files, minutes=20, statuses=None):
        """statuses: optional list parallel to files of "complete" | "partial" | None."""
        self.files = list(files)
        self.statuses = list(statuses) if statuses is not None else [None] * len(self.files)
        if len(self.statuses) != len(self.files):
            raise ValueError("statuses must be parallel to files")
        self.page = 0
        self.selected = 0 if self.files else None
        self.minutes = minutes
        self.warning = ""

    @property
    def pages(self):
        return max(1, -(-len(self.files) // PAGE_SIZE))

    def _page_indices(self):
        start = self.page * PAGE_SIZE
        return range(start, min(start + PAGE_SIZE, len(self.files)))

    def buttons(self):
        bs = [Button(40, 90 + row * ROW_H, 944, ROW_H - 8, "file", i)
              for row, i in enumerate(self._page_indices())]
        if self.pages > 1:
            if self.page > 0:
                bs.append(Button(PREV_X, 20, PAGE_BTN_W, 52, "page", -1))
            if self.page < self.pages - 1:
                bs.append(Button(NEXT_X, 20, PAGE_BTN_W, 52, "page", 1))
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
            elif b.action == "page":
                self.page += b.arg
            elif b.action == "minutes":
                self.minutes = b.arg
            elif b.action == "adjust":
                self.minutes = max(MIN_MINUTES, min(MAX_MINUTES, self.minutes + b.arg))
            elif b.action == "start":
                return self.selected is not None
            return False
        return False

    @staticmethod
    def _marker(d, b, status):
        """Filled circle = recorded in full, outline = partial, nothing = never recorded."""
        if status is None:
            return
        cx, cy, r = b.x + 16 + MARK_R, b.y + b.h // 2, MARK_R
        d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=FG if status == "complete" else None,
                  outline=FG, width=3)

    def render(self):
        img = Image.new("RGB", (W, H), BG)
        d = ImageDraw.Draw(img)
        f = _font(28)
        title = "Choose audio" if self.files else "No audio files in rig/stimuli/"
        d.text((40, 30), title, font=_font(36), fill=FG)
        if self.pages > 1:
            d.text(((PREV_X + PAGE_BTN_W + NEXT_X) // 2, 46), f"page {self.page + 1}/{self.pages}", font=f, fill=FG, anchor="mm")
        for b in self.buttons():
            if b.action == "file":
                on, label = b.arg == self.selected, _fit(d, self.files[b.arg], f, b.w - 32 - MARK_W)
            elif b.action == "page":
                on, label = False, "<" if b.arg < 0 else ">"
            elif b.action == "minutes":
                on, label = b.arg == self.minutes, f"{b.arg} min"
            elif b.action == "adjust":
                on, label = False, f"{b.arg:+d}"
            else:
                on, label = self.selected is not None, "Start"
            d.rounded_rectangle((b.x, b.y, b.x + b.w, b.y + b.h), radius=8, fill=HI if on else BTN)
            tx = b.x + 16
            if b.action == "file":
                self._marker(d, b, self.statuses[b.arg])
                tx += MARK_W
            d.text((tx, b.y + b.h // 2), label, font=f, fill=FG, anchor="lm")
        d.text((40, 545), "Session length", font=f, fill=FG, anchor="lm")
        d.text((630, 612), f"{self.minutes} min", font=f, fill=FG, anchor="mm")
        if self.selected is not None:   # the selection may be on another page: always say what Start plays
            small = _font(24)
            d.text((40, 682), _fit(d, f"Selected: {self.files[self.selected]}", small, INFO_W), font=small,
                   fill=FG, anchor="lm")
        if self.warning:
            small = _font(22)
            d.text((40, 726), _fit(d, self.warning, small, INFO_W), font=small, fill=WARN, anchor="lm")
        return img


def render_message(text):
    img = Image.new("RGB", (W, 300), BG)
    ImageDraw.Draw(img).text((W // 2, 150), text, font=_font(36), fill=FG, anchor="mm")
    return img
