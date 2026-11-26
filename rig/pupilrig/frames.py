"""Per-eye images: uniform gray with a head-locked fixation dot, and full white for sync flashes."""
import math

import numpy as np


def eye_image(w, h, proj, gray, dot_level, dot_radius_deg):
    left, right, top, bottom = proj
    img = np.full((h, w, 3), gray, np.uint8)
    if dot_radius_deg > 0:
        cx = -left / (right - left) * w
        # OpenVR's raw top/bottom are effectively swapped for this purpose:
        # only bottom / (bottom - top) makes the two eyes' dots fuse (Beyond 2e).
        cy = bottom / (bottom - top) * h
        r = math.tan(math.radians(dot_radius_deg)) / (right - left) * w
        yy, xx = np.ogrid[:h, :w]
        img[(xx + 0.5 - cx) ** 2 + (yy + 0.5 - cy) ** 2 <= r * r] = dot_level
    return img


def white_image(w, h):
    return np.full((h, w, 3), 255, np.uint8)
