#!/usr/bin/env python3
"""Photographic Studio (trial) - subject light: the photo's own pixels, with G's light and colour on the subject.
Used by look_route.py on the picture it made (the photo's pixels re-toned after G), never by hand:
  subject   what is vivid in the photo, or dull there in the shade but of the hue G shows vividly at that very place, and only
            where vivid things stand close together: gets G's regional light and colour in full;
  neutral   brick, tile, plaster, wood: keeps the photo's own colour. The warmth of the light may stay, a coat of paint may not;
  between   last: region by region, light and colour must lie between the photo and G. Anything else is a stain, a glow or a
            washed-out patch this program made itself.
2026-12-29: the owner saw "AI" at first glance in v1.6.9 finals (red maples; arcade and timber house painted golden), accepted
this treatment on the maples (trial 3) and then on five more photos (panels, flowering tree, pond in the rain, boat, pavilion).
A grade without the regional light had lost 0:5 to v1.6.9 the same day, so the subject's light is what keeps the impact.
Not for exhibits (wanted): dark museum pieces came out stained (painted silk orange, yellow glass pink), so those keep the v1.6.9
routes: genre=museum, or a photo whose median L* is under MIN_MEDIAN.
numpy + Pillow; OpenCV or cvlite. Pictures are sRGB 0..1 arrays of one size."""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from look_transfer import cv2
from ps_common import blur, guided, lab_to_lin, srgb_to_lab, to_srgb

MIN_MEDIAN = 20.0     # 27 photos: every stained exhibit but two was darker, every garden and building brighter


def wanted(median_L, genre=None):
    return genre != 'museum' and median_L >= MIN_MEDIAN


def ramp(x, low, high):
    t = np.clip((x - low) / (high - low), 0, 1)
    return (t * t * (3 - 2 * t)).astype(np.float32)


def soft(x, sigma):
    """Small Gaussian blur (the box passes of ps_common.blur are too coarse under 3 px)."""
    return cv2.GaussianBlur(np.ascontiguousarray(x, np.float32), (0, 0), float(sigma))


def sky(lab):
    """Blue or pale smooth area that reaches the top edge."""
    L = lab[..., 0]
    smooth = soft(np.abs(L - soft(L, 2)), 3) < 1.2
    clear = smooth & (L > 45) & ((lab[..., 2] < -6) | ((L > 78) & (np.hypot(lab[..., 1], lab[..., 2]) < 8)))
    _, places = cv2.connectedComponentsWithStats(clear.astype(np.uint8))[:2]
    top = np.unique(places[:max(4, L.shape[0] // 100)])
    return soft(np.isin(places, top[top > 0]), 1.5)


def small(x, step):
    height, width = x.shape
    return np.asarray(Image.fromarray(np.float32(x)).resize((width // step, height // step), Image.BOX))


def large(x, shape):
    return np.asarray(Image.fromarray(np.float32(x)).resize((shape[1], shape[0]), Image.BILINEAR))


class Parts:
    def __init__(self, original, look, aligned, coverage=None):
        self.photo, self.look, self.draft = (srgb_to_lab(x).astype(np.float32) for x in (original, look, aligned))
        photo, draft = self.photo, self.draft
        s = self.scale = max(photo.shape[:2]) / 1536
        self.sky = sky(photo)
        open_ = 1 - self.sky
        pa, pb, da, db = (soft(x[..., c], 1.2 * s) for x in (photo, draft) for c in (1, 2))
        own, drawn = np.hypot(pa, pb), np.hypot(da, db)
        vivid = ramp(drawn, 20, 30) * open_
        if coverage is not None:
            vivid = vivid * (coverage > .99)
        reach = int(9 * s) | 1
        near = cv2.dilate(vivid, np.ones((reach, reach), np.uint8))
        weight = soft(vivid, 4 * s) + 1e-3
        ga, gb = soft(draft[..., 1] * vivid, 4 * s) / weight, soft(draft[..., 2] * vivid, 4 * s) / weight
        same = (pa * ga + pb * gb) / (own * np.hypot(ga, gb) + 1e-3)
        level = soft(photo[..., 0], 1.5 * s)
        # single red fish in dark water would light up the water round them: only where vivid things stand close together
        dense = ramp(soft(vivid, 9 * s), .22, .5)
        # dull in the photo, but in the shade and of the hue G shows here; in the light the photo's own colour is right
        shaded = near * dense * ramp(own, 3, 7) * ramp(same, .72, .88) * (1 - ramp(level, 42, 54)) * ramp(level, 5, 12)
        self.subject = np.maximum(ramp(own, 16, 26) * dense, shaded) * open_
        self.neutral = (1 - ramp(soft(own, 3 * s), 18, 30)) * (1 - ramp(own, 24, 34)) * open_ * (1 - self.subject)
        self.vivid = vivid
        self.lit = ramp(level, 30, 50), ramp(soft(draft[..., 0], 1.5 * s), 27, 45)
        self.hues = np.arctan2(pb, pa), np.arctan2(db, da)

        self.base = self.look.copy()
        turn_a, turn_b = (self.look[..., c] - photo[..., c] for c in (1, 2))
        keep_b = np.clip(turn_b, -6, 5)
        keep_a = np.clip(turn_a, -1.5 - .2 * np.abs(keep_b), 1.5 + .35 * np.maximum(keep_b, 0))
        self.base[..., 1] += self.neutral * (keep_a - turn_a)
        self.base[..., 2] += self.neutral * (keep_b - turn_b)

    def gain(self):
        """How far the subject is from G, place by place: lit and shaded parts apart, each hue family apart."""
        step = 4 if min(self.photo.shape[:2]) >= 400 else 1
        radius = 22 * self.scale / step
        shape = self.photo.shape[:2]
        total, weights = np.zeros_like(self.photo), np.zeros(shape, np.float32)

        def of_hue(hue, centre):
            return np.clip(np.cos(hue - centre), 0, 1) ** 4
        for centre in np.radians(np.arange(0, 360, 45)):
            for lit in (True, False):
                mine, theirs = (x if lit else 1 - x for x in self.lit)
                mine = self.subject * of_hue(self.hues[0], centre) * mine
                theirs = self.vivid * of_hue(self.hues[1], centre) * theirs
                if mine.max() < .05:
                    continue
                weights += mine
                n_mine, n_theirs = blur(small(mine, step), radius), blur(small(theirs, step), radius)
                sure = ramp(np.minimum(n_mine, n_theirs), .004, .03)
                if sure.max() <= 0:
                    continue
                for c, most in enumerate((14, 22, 22)):
                    gap = (blur(small(self.draft[..., c] * theirs, step), radius) / (n_theirs + 1e-4)
                           - blur(small(self.base[..., c] * mine, step), radius) / (n_mine + 1e-4))
                    total[..., c] += mine * large(sure * np.clip(gap, -most, most), shape)
        return total / np.maximum(weights, 1e-3)[..., None] * self.subject[..., None]

    def picture(self):
        out = self.base + self.gain()
        L = out[..., 0]
        unit = np.clip(L / 100, 0, 1).astype(np.float32)
        calm = guided(unit, unit, max(2, round(8 * self.scale)), .0144) * 100
        out[..., 0] = L - self.neutral * .18 * np.clip(L - calm, -12, 12)        # brick and tile step back a little
        sun = ramp(soft(self.photo[..., 0], 2 * self.scale), 60, 80) * (1 - self.sky) * (1 - self.subject)
        out[..., 0] += np.maximum(self.photo[..., 0] * .95 - out[..., 0], 0) * soft(sun, 2 * self.scale) * .8     # sunlit stays lit
        out[..., 0] = np.clip(out[..., 0], 0, 100)
        return self.between(out)

    def between(self, out):
        """Returns (picture, share of the frame whose light was off, whose colour was off, that was washed out)."""
        def region(x):
            return np.stack([blur(x[..., c], 6 * self.scale) for c in range(3)], -1)
        photo, draft, now = region(self.photo), region(self.draft), region(out)
        low, high = np.minimum(photo[..., 0], draft[..., 0]) - 1.5, np.maximum(photo[..., 0], draft[..., 0]) + 1.5
        light = np.clip(now[..., 0], low, high) - now[..., 0]
        a, b, x = photo[..., 1:], draft[..., 1:], now[..., 1:]
        line = b - a
        t = np.clip(((x - a) * line).sum(-1) / ((line * line).sum(-1) + 1e-3), 0, 1)
        nearest = a + t[..., None] * line
        away = np.linalg.norm(x - nearest, axis=-1)
        back = (nearest - x) * (np.maximum(away - 2.5, 0) / (away + 1e-3))[..., None]
        out = out.copy()
        out[..., 1:] += back
        out[..., 0] += light
        # no more washed out than both the photo and the draft are
        level, strength = np.maximum(now[..., 0] + light, 1), np.linalg.norm(x + back, axis=-1)
        c_photo, c_draft = np.linalg.norm(a, axis=-1), np.linalg.norm(b, axis=-1)
        rich = .92 * np.minimum(c_photo / np.maximum(photo[..., 0], 8), c_draft / np.maximum(draft[..., 0], 8))
        need = np.minimum(rich * level, 1.05 * np.maximum(c_photo, c_draft))
        more = 1 + (np.clip(need / (strength + 1e-3), 1, 2.2) - 1) * ramp(np.minimum(c_photo, c_draft), 10, 20)
        out[..., 1:] *= more[..., None]
        out[..., 0] = np.clip(out[..., 0], 0, 100)
        return out, [round(float(share.mean()), 3) for share in (np.abs(light) > 1, away > 4, more > 1.05)]


def relight(original, look, aligned, coverage=None, signs=()):
    """(picture, report). signs: boxes (0..1) of lettering, which never gets darker than the look route left it."""
    parts = Parts(original, look, aligned, coverage)
    lab, corrected = parts.picture()
    height, width = lab.shape[:2]
    for x0, y0, x1, y1 in signs:
        box = np.zeros((height, width), np.float32)
        box[int(y0 * height):int(np.ceil(y1 * height)), int(x0 * width):int(np.ceil(x1 * width))] = 1
        lab[..., 0] += np.maximum(parts.look[..., 0] - lab[..., 0], 0) * soft(box, 4 * parts.scale)
    return (np.clip(to_srgb(lab_to_lin(lab)), 0, 1).astype(np.float32),
            {'subject_share': round(float(parts.subject.mean()), 3), 'corrected': dict(zip(('light', 'colour', 'washed'), corrected))})


if __name__ == '__main__':
    raise SystemExit(__doc__)
