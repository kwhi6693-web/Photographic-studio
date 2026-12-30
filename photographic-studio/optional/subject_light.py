#!/usr/bin/env python3
"""Photographic Studio - subject light: the photo's own pixels, with G's light and colour on the subject.
Used by look_route.py on the picture it made (the photo's pixels re-toned after G), never by hand:
  subject   what is vivid in the photo, or dull there in the shade but of the hue G shows vividly at that very place, and only
            where vivid things stand close together: gets G's regional light and colour in full;
  neutral   brick, tile, plaster, wood: keeps the photo's own colour. The warmth of the light may stay, a coat of paint may not;
  sky       a blue sky is the photo's plus the broad gradient of G's change; a dusk sky takes DUSK_SHARE of G's change of colour,
            only where the photo itself fades from cool to warm that way (the owner chose 75 %, 2026-12-30);
  between   last: region by region, light and colour must lie between the photo and G. Anything else is a stain, a glow or a
            washed-out patch this program made itself. No pixel is moved further than it is off itself: a region that lies
            across an edge must not light up what is on the other side of it.
  one sky   a plain area at the top of the frame that is vivid in one place and dull in another (a sunset without any blue)
            is left as the look route made it, all of it: half of it treated as the subject showed as a patch with a border.
2026-12-29: the owner saw "AI" at first glance in v1.6.9 finals (red maples; arcade and timber house painted golden), accepted
this treatment on the maples (trial 3) and then on five more photos (panels, flowering tree, pond in the rain, boat, pavilion).
A grade without the regional light had lost 0:5 to v1.6.9 the same day, so the subject's light is what keeps the impact.
Not for exhibits (wanted): dark museum pieces came out stained (painted silk orange, yellow glass pink), so those go
through photo_grade.py: genre=museum, or a photo whose median L* is under MIN_MEDIAN.
numpy + Pillow; OpenCV or cvlite. Pictures are sRGB 0..1 arrays of one size."""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from look_transfer import cv2, open_edge
from ps_common import blur, guided, lab_to_lin, srgb_to_lab, to_srgb

DARK_FLOOR = .55
OPEN_SKY = .35
DUSK_AREA, DUSK_FADE, DUSK_SAME = .12, 8, .8
HAZE = 6, 26
JOIN_STEPS = 3
SPLIT = .05, .95     # a plain area of which this share counts as the subject is neither subject nor background
SHIFT = 5            # G may draw an outline this many pixels away (frame of 1536)
DUSK_SHARE = .75     # how much of G's change of colour a dusk sky takes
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
    found = np.isin(places, top[top > 0])
    if found.any() and np.median(lab[..., 2][found]) > -6:
        # pale: sky, or just a light wall or screen? A sky ends at things; part of a wall ends nowhere and would show as a stain
        whole = cv2.dilate(found.astype(np.float32), np.ones((21, 21), np.uint8)) > .5
        if open_edge(lab, whole) > OPEN_SKY:
            found[:] = False
    return soft(found, 1.5)


def blue_sky(lab):
    """(core, alpha) of a plain or cloudy blue sky in the upper part of the frame; None when there is none, or when its outline
    does not follow edges of the photo (half a dusk sky: a border would show in the middle of it).
    alpha: how much of each pixel is sky, so that roofs, twigs and lamps keep the photo's own soft outline."""
    s = max(lab.shape[:2]) / 1536
    L = lab[..., 0]
    smooth = soft(np.abs(L - soft(L, 2 * s)), 3 * s) < 1.2
    clear = smooth & (L > 30) & (lab[..., 2] < -9) & (lab[..., 2] < -1.2 * np.abs(lab[..., 1]))
    _, places = cv2.connectedComponentsWithStats(clear.astype(np.uint8))[:2]
    ids, sizes = np.unique(places, return_counts=True)
    high = np.unique(places[:L.shape[0] // 6])
    core = np.isin(places, [i for i, size in zip(ids, sizes) if i > 0 and size > .003 * L.size and i in high])
    if core.mean() < .03:
        return None
    alpha = outline(lab, core, s)
    return (core.astype(np.float32), alpha) if open_edge(lab, alpha > .5) <= OPEN_SKY else None


def outline(lab, core, s):
    """alpha for a sky whose sure part is core."""
    core = core.astype(np.float32)
    reach = 14 * s
    near = blur(core, reach)
    sky_colour = np.stack([blur(lab[..., c] * core, reach) / (near + 1e-4) for c in range(3)], -1)
    # what stands in front of the sky: clearly another colour than the sky beside it
    apart = np.linalg.norm(lab - sky_colour, axis=-1)
    front = ((apart > 18) & (core < .5)).astype(np.float32)
    beside = blur(front, 5 * s)
    front_colour = np.stack([blur(lab[..., c] * front, 5 * s) / (beside + 1e-4) for c in range(3)], -1)
    line = front_colour - sky_colour
    share = ((lab - sky_colour) * line).sum(-1) / ((line * line).sum(-1) + 1e-3)
    alpha = np.where(beside > .02, 1 - np.clip(share, 0, 1), 1 - ramp(apart, 7, 20)) * ramp(near, .002, .02)
    return np.maximum(core, alpha).astype(np.float32)


def plain_top(lab):
    """A large area at the top edge without a single step in it, or None."""
    s = max(lab.shape[:2]) / 1536
    L = lab[..., 0]
    calm = [soft(lab[..., c], 2.5 * s) for c in range(3)]
    k = max(1, round(5 * s))
    step = np.zeros_like(L)
    for x in calm:
        wide = np.pad(x, k, 'edge')
        step += (wide[k:-k, 2 * k:] - wide[k:-k, :-2 * k]) ** 2 + (wide[2 * k:, k:-k] - wide[:-2 * k, k:-k]) ** 2
    clear = (soft(np.abs(L - soft(L, 2 * s)), 3 * s) < 1.2) & (L > 25) & (step < 16)
    _, places = cv2.connectedComponentsWithStats(clear.astype(np.uint8))[:2]
    ids, sizes = np.unique(places, return_counts=True)
    high = np.unique(places[:max(4, L.shape[0] // 50)])
    core = np.isin(places, [i for i, size in zip(ids, sizes) if i > 0 and size > .05 * L.size and i in high])
    return core if core.mean() >= DUSK_AREA else None


def fading_sky(lab, core=None):
    """(core, alpha) of a sky at dusk or dawn: a plain area at the top edge (core, when known), cool above and warmer
    towards the horizon. Such a sky fades through grey, so no colour rule finds all of it. A wall or a screen is warm or grey
    all over, and is refused."""
    s = max(lab.shape[:2]) / 1536
    L = lab[..., 0]
    core = plain_top(lab) if core is None else core
    if core is None or not core.any():
        return None
    warmth = soft(lab[..., 2], 2.5 * s)
    rows = np.flatnonzero(core.any(1))
    top, foot = (np.median(warmth[part][core[part]]) for part in
                 (slice(rows[0], rows[0] + max(1, len(rows) // 6)), slice(rows[-1] - max(1, len(rows) // 6), rows[-1] + 1)))
    if top > -5 or foot - top < DUSK_FADE:
        return None
    # haze over the horizon has no edge either: there the sky lets go little by little, as far as the haze itself changes
    alpha, core = outline(lab, core, s), core.astype(np.float32)
    shape = L.shape
    far = [large(blur(small(x, 4), 60 * s / 4), shape) for x in (core, *(lab[..., c] * core for c in range(3)))]
    apart = np.sqrt(sum((soft(lab[..., c], 2 * s) - far[c + 1] / (far[0] + 1e-3)) ** 2 for c in range(3)))
    plain = 1 - ramp(soft(np.abs(L - soft(L, 2 * s)), 6 * s), .7, 1.6)          # facades and lit windows are no haze
    haze = (1 - ramp(apart, HAZE[0], HAZE[1])) * ramp(far[0], .02, .3) * plain
    return core, np.maximum(alpha, haze)


def dusk_sky(photo, draft, plain=None):
    """The sky of a dusk photo, only when G made more of the fade that the photo itself has: never a sunset G made up."""
    found = fading_sky(photo, plain)
    if found is None:
        return None
    core = found[0]
    spread = [np.stack([broad(x[..., c], core, .026 * max(core.shape)) for c in (1, 2)], -1)[core > 0][::97] for x in (photo, draft)]
    mine, theirs = (x - x.mean(0) for x in spread)
    size = [float(np.sqrt((x ** 2).sum(1).mean())) for x in (mine, theirs)]
    same = float((mine * theirs).sum(1).mean()) / (size[0] * size[1] + 1e-3)
    return found if same > DUSK_SAME and size[1] > size[0] else None


def clean_sky(photo, picture, draft, coverage=None, plain=None):
    """The photo's own blue sky plus only the broad gradient of G's change. 2026-12-29, black facade against a blue sky: the
    transfer left a violet band and a bright rim along the facade, and holding the sky's hue afterwards left blotches."""
    found, much = blue_sky(photo), 1
    if found is None:
        found, much = dusk_sky(photo, draft, plain), DUSK_SHARE
    if found is None:
        return picture, 0.0
    core, alpha = found
    longest = max(core.shape)
    seen = core if coverage is None else core * (coverage > .99)
    land = (1 - ramp(alpha, 0, .1)).astype(np.float32)
    out = picture.copy()
    for c in range(3):
        change = broad(draft[..., c] - photo[..., c], seen, .05 * longest) * (much if c else 1)
        beside = broad(picture[..., c] - photo[..., c], land, 6 * longest / 1536, 2)
        mixed = photo[..., c] + alpha * change + (1 - alpha) * beside
        edge = np.clip(ramp(alpha, 0, .1) + 0, 0, 1)
        out[..., c] = picture[..., c] * (1 - edge) + mixed * edge
    return out, round(float(core.mean()), 3)


def broad(value, weight, sigma, k=8):
    """Weighted mean over a wide neighbourhood, worked out on a small copy."""
    height, width = value.shape
    k = max(1, min(k, min(height, width) // 50))
    size = (max(1, width // k), max(1, height // k))

    def shrunk(x):
        return blur(np.asarray(Image.fromarray(np.float32(x)).resize(size, Image.BOX), np.float32), max(1, sigma / k))
    # far from any weight the mean of the whole keeps the value sensible
    total = float((value * weight).sum() / max(float(weight.sum()), 1e-3))
    mean = (shrunk(value * weight) + 1e-3 * total) / (shrunk(weight) + 1e-3)
    return np.asarray(Image.fromarray(np.float32(mean)).resize((width, height), Image.BICUBIC), np.float32)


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
        # one material is lit as a whole: what looks the same as the subject beside it, in the photo and in G, belongs to it
        # (a bamboo blind that G drew C* 20 at the ends and 30 in the middle came out orange with grey ends)
        def beside(a, b, mask, near_, far_):
            share, mean_a, mean_b = (large(blur(small(x * mask, 4), 45 * s / 4), a.shape) for x in (np.ones_like(a), a, b))
            away = np.hypot(a - mean_a / (share + 1e-3), b - mean_b / (share + 1e-3))
            return (1 - ramp(away, near_, far_)) * ramp(share, .03, .2)
        alike = beside(da, db, vivid, 8, 14) * ramp(drawn, 12, 17) * open_
        if coverage is not None:
            alike = alike * (coverage > .99)
        dim = alike * ramp(own, 3, 7) * (1 - ramp(level, 42, 54)) * ramp(level, 5, 12)
        for _ in range(JOIN_STEPS):              # step by step along the material: its far end may be a little duller
            self.subject = np.maximum(self.subject, beside(pa, pb, self.subject, 3, 7) * dim)
        vivid = np.maximum(vivid, alike)
        plain = plain_top(photo)
        self.plain = np.zeros(level.shape, bool) if plain is None else plain
        self.one_sky = 0.
        if self.plain.any() and SPLIT[0] < float(self.subject[self.plain].mean()) < SPLIT[1]:
            whole = outline(photo, self.plain, s)
            self.one_sky = round(float(self.plain.mean()), 3)
            self.subject, vivid, open_ = self.subject * (1 - whole), vivid * (1 - whole), open_ * (1 - whole)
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

        def off(photo, draft, now):
            """How far light and colour are from the nearest value between the photo and G."""
            low, high = np.minimum(photo[..., 0], draft[..., 0]) - 1.5, np.maximum(photo[..., 0], draft[..., 0]) + 1.5
            a, b, x = photo[..., 1:], draft[..., 1:], now[..., 1:]
            line = b - a
            t = np.clip(((x - a) * line).sum(-1) / ((line * line).sum(-1) + 1e-3), 0, 1)
            nearest = a + t[..., None] * line
            away = np.linalg.norm(x - nearest, axis=-1)
            return (np.clip(now[..., 0], low, high) - now[..., 0],
                    (nearest - x) * (np.maximum(away - 2.5, 0) / (away + 1e-3))[..., None], away)
        photo, draft, now = region(self.photo), region(self.draft), region(out)
        light, back, away = off(photo, draft, now)
        # 2026-12-30, a red tail fin against pale hills: the hills beside it were lit with it, a pale rim all along the fin, and
        # the fin's own edge went dull. So each pixel is asked too, wherever within SHIFT px G may have drawn the outline
        own, drawn, made = (np.stack([soft(x[..., c], 2 * self.scale) for c in range(3)], -1) for x in (self.photo, self.draft, out))
        rows, columns = (np.arange(n) for n in light.shape)
        reach = max(1, round(SHIFT * self.scale))
        most, part, length = np.abs(light), np.ones_like(light), (back * back).sum(-1) + 1e-3
        for down, right in ((0, 0), (reach, 0), (-reach, 0), (0, reach), (0, -reach)):
            there = drawn[np.clip(rows + down, 0, rows[-1])][:, np.clip(columns + right, 0, columns[-1])]
            light_here, back_here, _ = off(own, there, made)
            most = np.minimum(most, np.maximum(np.sign(light) * light_here, 0))
            part = np.minimum(part, np.clip((back * back_here).sum(-1) / length, 0, 1))
        light, back = np.sign(light) * most, back * part[..., None]
        a, b, x = photo[..., 1:], draft[..., 1:], now[..., 1:]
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
        return out, [round(float(share.mean()), 3) for share in (np.abs(light) > 1, (away > 4) & (part > .25), more > 1.05)]


def not_too_dark(photo, lab):
    """(picture, share of the photo mixed back in). A draft that is far too dark must not take the photo down with it: the
    median L* stays at DARK_FLOOR of the photo's (the owner's limit since v1.6.3)."""
    median = lambda t: float(np.median(lab[..., 0] + t * (photo[..., 0] - lab[..., 0])))
    least = DARK_FLOOR * float(np.median(photo[..., 0]))
    if median(0) >= least:
        return lab, 0.
    low, high = 0., 1.
    for _ in range(12):
        middle = (low + high) / 2
        low, high = (low, middle) if median(middle) >= least else (middle, high)
    return lab + high * (photo - lab), round(high, 3)


def relighter(original, look, aligned, coverage=None):
    """signs -> (picture, report). The picture is worked out once; only the lettering differs from one call to the next."""
    parts = Parts(original, look, aligned, coverage)
    picture, corrected = parts.picture()
    picture, sky_share = clean_sky(parts.photo, picture, parts.draft, coverage, parts.plain)
    picture, back = not_too_dark(parts.photo, picture)
    height, width = picture.shape[:2]
    before, scale = parts.look[..., 0], parts.scale
    report = {'subject_share': round(float(parts.subject.mean()), 3), 'blue_sky': sky_share, 'one_sky': parts.one_sky,
              'photo_mixed_back': back, 'corrected': dict(zip(('light', 'colour', 'washed'), corrected))}
    del parts

    def render(signs=()):
        lab = picture.copy()
        for x0, y0, x1, y1 in signs:
            box = np.zeros((height, width), np.float32)
            box[int(y0 * height):int(np.ceil(y1 * height)), int(x0 * width):int(np.ceil(x1 * width))] = 1
            lab[..., 0] += np.maximum(before - lab[..., 0], 0) * soft(box, 4 * scale)
        return np.clip(to_srgb(lab_to_lin(lab)), 0, 1).astype(np.float32), dict(report)
    return render


def relight(original, look, aligned, coverage=None, signs=()):
    """(picture, report). signs: boxes (0..1) of lettering, which never gets darker than the look route left it."""
    return relighter(original, look, aligned, coverage)(signs)


if __name__ == '__main__':
    raise SystemExit(__doc__)
