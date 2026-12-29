#!/usr/bin/env python3
"""Photographic Studio v1.6.8 - last step of the look route (look_route.py), never run by hand.
look_transfer.py re-tones the original's pixels with G's light and colour. This step decides how far that may go.

The look must not sink the photo: its median L* stays at 55 % of the original's or more (FLOOR). Until v1.6.7 only L* was
lifted, G's low chroma stayed, and the photo turned grey (2026-12-26 garden: bamboo saturation 146 -> 50).

When the floor is needed, in this order, later rules win:
  1 brightness   one smooth curve: the brighter a tone is in the photo, the closer it returns to the photo; shadows keep
                 G's depth. Colour keeps its proportion while it is lifted.
  2 colour       G's colour for the KINDS of colour G drew faithfully, the photo's own for the kinds it redrew (foliage).
                 Sunlit warm things take G's light, but what has a clear colour of its own (a golden mat) keeps its hue,
                 and a pale lit wall may get as warm as G made it but not turn towards pink
  3 vivid        what is vivid in the photo does not get more vivid (warm sunlit stone is exempt)
  4 dark         in the dark always the photo's own colour
  5 blue sky     one broad gradient of G's sky tone laid on the photo's own sky, skipping rule 1; a clear sky that gets
                 darker gets bluer, however grey G drew it, but it does not glow (SKY_LIMIT). Sky reaches into the upper
                 part of the frame: not a window pane, a stand, water or sunlit tiles (2026-12-28). All of it down to the
                 horizon is treated alike, fading out towards a sunset; clouds and white walls are left out
  6 lettering    inside the boxes around signs: no sky, and dim lettering is never darker than in the photo. Other keep
                 boxes (twigs, fruit, people) do not come here: held as well, they stood out as bright squares
  7 no stranger  last, outside the sky and where G drew what is in the photo: a colour outside everything between the
                 photo's and G's goes back between the two, whichever rule it came from
When it is not needed, brightness stays as it is and only dark colours that neither the photo nor G has are taken back.

Every weight is a smooth function of the photo's own colour and brightness, not of a region: the first draft marked regions,
and branches that cut the sky into pieces left hard edges and halos. Inside foliage the gaps are judged by the average of
the gaps around them, because JPEG stores colour in small blocks. numpy + Pillow; OpenCV or cvlite. About 4-9 s."""
from functools import cached_property

import numpy as np
from PIL import Image
try:
    import cv2
except ImportError:
    import cvlite as cv2

from ps_common import blur, lab_to_lin, lin_to_lab, to_linear, to_srgb
from look_transfer import apply_lut, confidence, fit_lut, register

FLOOR = 0.55                 # median L* of the result against the original
LIT, LIT_RAMP = 0.92, (3, 40)            # rule 1: share returned in the brightest tones; ramp above the photo's median L*
FAITHFUL = (0.10, 0.08)                  # rule 2: confidence where G's colour starts to count, and the width of the ramp
FAR = (4.0, 0.70)                        # rule 2: G's colour may differ by 4 + 0.7 x the photo's own chroma
VIVID = (2.1, 0.98, 0.24, 0.48)          # rule 3: saturation limit falls from 2.1x to 0.98x between these saturations
TURN, COLOURED = 4.0, (25, 40)            # rule 2: degrees G may turn the hue of a sunlit thing with a clear colour of its own (chroma)
PALE_TURN, PALE = 8.0, (5, 10)            # rule 2: the same for a sunlit pale one, such as a grey wall (2026-12-27: 15 degrees were pink)
DARK = (14, 26)                          # rule 4: L* below / above which the photo's / G's colour is used
SKY_MIN = 0.45                           # rule 5: the sky keeps at least this share of its luminance
SKY_TOP, SKY_AREA = 0.25, 0.003          # rule 5: some open sky of at least this share of the frame reaches into its upper quarter
SKY_EVEN = 2.0                           # rule 5: a sky changes less than this (L*) over 22 px, a cloud more
SKY_FADE = (-12, 30)                     # rule 5: the range of b* over which the sky's treatment ends towards a warm horizon
WARM = (6, 16)                           # rule 5: b* from which something is too warm to be sky
SKY_DEPTH, SKY_VIVID = 0.80, 0.50        # rule 5: how much of a clear sky's natural deepening it gets, and up to which saturation
SKY_LIMIT = 0.66                         # rule 5: a sky G drew more vivid than this, and than the photo's, is held here
FOREIGN = (3, 7)                         # rule 7: distance (a*b*) from the colours of the photo and G where a colour goes back
SINK = 0.10                              # rule 6: bright lettering may get this much darker than in the photo, dim lettering not at all
LUMA = np.array([0.2126729, 0.7151522, 0.072175], np.float32)


def f32(x):
    return np.asarray(x, np.float32)


def ramp(x, low, high):
    t = np.clip((x - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def wide_blur(x, radius):
    """blur() for wide radii at a reduced size: the same to within a fraction of a level, several times faster (phones)"""
    k = int(radius / 3)
    if k < 2:
        return blur(x, radius)
    h, w = x.shape
    small = Image.fromarray(f32(x)).resize((max(1, round(w / k)), max(1, round(h / k))), Image.BOX)
    return np.asarray(Image.fromarray(f32(blur(np.asarray(small), radius / k))).resize((w, h), Image.BILINEAR))


def median_below(x, limit):
    """np.median(x) < limit, by counting: the median itself is only needed when it lies between two values"""
    below, half = int(np.count_nonzero(x < limit)), x.size // 2
    return below > half if x.size % 2 or below != half else bool(np.median(x) < limit)


def luminance(L):
    return np.where(L > 8, ((L + 16) / 116) ** 3, L / 903.3)


def at_brightness(linear, L_from, L_to):
    """the same colour at another brightness: a gain in linear light, so saturation does not change"""
    return np.maximum(linear, 0) * ((luminance(L_to) + 1e-4) / (luminance(L_from) + 1e-4))[..., None]


def strongest(x):
    """x.max(-1) for three colours, several times faster"""
    return np.maximum(np.maximum(x[..., 0], x[..., 1]), x[..., 2])


def saturation(linear):
    # the weakest and the strongest colour in linear light are the weakest and the strongest on the screen as well
    weakest = np.minimum(np.minimum(linear[..., 0], linear[..., 1]), linear[..., 2])
    low, high = (np.clip(to_srgb(np.clip(x, 0, 1)), 0, 1) for x in (weakest, strongest(linear)))
    return 1 - low / np.maximum(high, 1e-3)


def masked_mean(x, weight, radius):
    n = wide_blur(weight, radius)
    return np.stack([(wide_blur(x[..., c] * weight, radius) + 1e-7) / (n + 1e-7) for c in range(3)], -1)


def smooth_ab(lab):
    return np.stack([blur(lab[..., 1], 3), blur(lab[..., 2], 3)], -1)


def outside(photo, draft, lab, L0, L, held=False, L_draft=None):
    """how far the colour of lab is from everything between the photo's and G's at the same brightness: what to add.
    held: the photo's hue as strong as G's colour is allowed as well - that is what rule 2 makes of a golden mat"""
    a = smooth_ab(lin_to_lab(np.clip(at_brightness(photo, L0, L), 0, 1)))
    b = smooth_ab(lin_to_lab(np.clip(at_brightness(draft, lin_to_lab(draft)[..., 0] if L_draft is None else L_draft, L), 0, 1)))
    p = smooth_ab(lab)

    def to_line(a, b):
        d = b - a
        return a + np.clip(((p - a) * d).sum(-1) / np.maximum((d * d).sum(-1), 1e-6), 0, 1)[..., None] * d - p
    miss = to_line(a, b)
    if not held:
        return miss
    size = lambda v: np.hypot(v[..., 0], v[..., 1])[..., None]
    c = a * np.maximum(size(b) / np.maximum(size(a), 1), 1)
    for other in (to_line(b, c), to_line(c, a)):
        miss = np.where(size(other) < size(miss), other, miss)
    side = lambda u, v: (v[..., 0] - u[..., 0]) * (p[..., 1] - u[..., 1]) - (v[..., 1] - u[..., 1]) * (p[..., 0] - u[..., 0])
    ab, bc, ca = side(a, b), side(b, c), side(c, a)
    within = ((ab > 0) & (bc > 0) & (ca > 0)) | ((ab < 0) & (bc < 0) & (ca < 0))
    return miss * (1 - within)[..., None]


def clean_dark(photo, draft, look, L0, L):
    """floor not needed: in the dark, a colour outside everything between the photo's and G's goes back between the two.
    Returns the new picture, where it changed, and the share that changed clearly."""
    lab = lin_to_lab(look)
    miss = outside(photo, draft, lab, L0, L)
    weight = (1 - ramp(blur(L0, 1.5), *DARK)) * ramp(np.linalg.norm(miss, axis=-1), 1.5, 4)
    lab[..., 1:] += miss * weight[..., None]
    return np.clip(to_srgb(np.clip(lab_to_lin(lab), 0, 1)), 0, 1), weight > 0, round(float((weight > 0.3).mean()), 3)


def real_sky(open_sky, reach):
    """Of the open bright blue places, those that are sky: one piece reaches into the upper quarter of the frame, the others
    begin above the lowest place that piece comes to. Not sky: a window pane, a display stand, water below the horizon.
    (2026-12-28: a study window came out bright blue, a museum stand turned gold green.) Returns the places and the horizon row."""
    h, w = open_sky.shape
    f = max(1, reach // 3)
    rows, columns = np.arange(h // f) * f + f // 2, np.arange(w // f) * f + f // 2
    small = f32(open_sky[np.ix_(rows, columns)])
    joined = cv2.dilate(small, np.ones((7, 7), np.uint8))                      # twigs do not part the sky
    count, labels, stats, _ = cv2.connectedComponentsWithStats(np.uint8(joined > 0))
    size = np.bincount(labels.ravel(), small.ravel(), count) / small.size
    top, bottom = stats[:, 1] + 3, stats[:, 1] + stats[:, 3] - 3
    anchors = [i for i in range(1, count) if size[i] >= SKY_AREA and top[i] < SKY_TOP * len(rows)]
    if not anchors:
        return None, 0
    horizon = max(bottom[i] for i in anchors)
    kept = np.isin(labels, [i for i in range(1, count) if top[i] < horizon])
    return open_sky * f32(cv2.resize(f32(kept), (w, h), interpolation=cv2.INTER_NEAREST)), min(h, int(horizon + 1) * f)


def one_sky(lab, open_sky, allowed, reach):
    """The whole even surface the open sky belongs to, down to the horizon: one sky, one treatment. Judged pixel by pixel a
    sky that fades to white was half deepened, and the border looked like a cloud (2026-12-28). It ends at real edges, clouds
    included. Towards a warm horizon it fades out over a wide stretch, so that a sunset keeps its glow. Returns how far each
    pixel is treated as sky, where the sky is, how little a pixel is a cloud or a wall in front of it, and the last row."""
    h, w = open_sky.shape
    f = max(1, reach // 3)
    rows, columns = np.arange(h // f) * f + f // 2, np.arange(w // f) * f + f // 2
    small = lambda x: f32(x[np.ix_(rows, columns)])
    large = lambda x: np.asarray(Image.fromarray(f32(x)).resize((w, h), Image.BILINEAR))
    bright = f32(allowed * ramp(lab[..., 0], 56, 64))
    n = np.maximum(blur(bright, reach / 2), 1e-3)
    mean = [small(blur(lab[..., c] * bright, reach / 2) / n) for c in range(3)]        # leaves and twigs left out
    step = max(1, round(reach / f))
    p = np.pad(mean[0], step, mode='edge')
    slope = np.maximum(np.abs(p[step:-step, 2 * step:] - p[step:-step, :-2 * step]), np.abs(p[2 * step:, step:-step] - p[:-2 * step, step:-step]))
    count, labels, _, _ = cv2.connectedComponentsWithStats(np.uint8((small(n) > 0.35) & (slope < SKY_EVEN)))
    seeds = small(open_sky)
    share = np.bincount(labels.ravel(), seeds.ravel(), count) / np.maximum(np.bincount(labels.ravel(), None, count), 1)
    wide = np.ones((6 * step + 1, 6 * step + 1), np.uint8)                              # gaps up to about 75 px
    kept = f32((labels > 0) & (share > 0.15)[labels])
    others = f32((labels > 0) & (kept < 1) & (np.bincount(labels.ravel(), None, count) >= wide.size)[labels])
    kept = np.maximum(kept, seeds * (1 - others))

    def carried(x, radius, of=kept):
        """x of the sky next to a place; where there is none, of the sky farther off"""
        a, b = wide_blur(of, radius), wide_blur(of, 5 * radius)
        return (wide_blur(f32(x * of), radius) + 0.02 * wide_blur(f32(x * of), 5 * radius)) / np.maximum(a + 0.02 * b, 1e-5)
    colour = [large(carried(m, 3 * reach / f)) for m in mean]
    fade = 1 - ramp(large(carried(mean[2], 10 * reach / f)), *SKY_FADE)
    by, far = (np.clip(large(wide_blur(kept, r * reach / f)) * 12, 0, 1) for r in (3, 14))
    # a cloud is brighter and whiter than the sky around it; so is the rim that phones sharpen next to leaves and roofs
    size = 2 * max(2, round(reach / 2)) + 1
    dark = cv2.dilate(f32(lab[..., 0] < colour[0] - 25), np.ones((size, size), np.uint8))
    L_, b_ = (large(carried(mean[c], 6 * reach / f)) for c in (0, 2))
    white = np.minimum((lab[..., 2] - b_) / np.maximum(-b_, 6), (lab[..., 0] - L_) / np.maximum(96 - L_, 6))
    cloud = np.clip(blur(f32(white), 1) * 1.15 - 0.15, 0, 1) * np.clip(1 - blur(dark, 2), 0, 1) * (b_ < -4) * by
    # what is next to the sky and has its colour belongs to it, up to the leaf's edge; so do the gaps inside a tree
    away = lab - np.stack(colour, -1)
    away = np.sqrt(np.where(away[..., 0] < 0, away[..., 0], away[..., 0] / 2) ** 2 + away[..., 1] ** 2 + away[..., 2] ** 2)
    like = 1 - ramp(blur(f32(away), 0.7), 6, 22)
    body = f32(small(bright) > 0.5)
    gaps = large(cv2.dilate(np.clip(body - cv2.dilate(cv2.erode(body, wide), wide), 0, 1), np.ones((3, 3), np.uint8)))
    # another even thing next to the sky (a white wall): its edge goes with what it looks more like
    wall = [large(carried(m, 1.5 * reach / f, others)) for m in mean]
    to_sky, to_wall = (blur(f32(np.linalg.norm(lab - np.stack(c, -1), axis=-1)), 0.7) for c in (colour, wall))
    a_wall = np.clip(large(wide_blur(others, 1.5 * reach / f)) * 20, 0, 1) * (1 - ramp((to_wall - to_sky) / (to_wall + to_sky + 2), -0.4, 0.2))
    place = large(kept) * bright
    whole = np.maximum(place, np.maximum(by, far * gaps) * like)
    down = np.nonzero(kept.mean(1) > 0.002)[0]
    return f32(whole * fade), place * f32(fade > 0.5), f32((1 - cloud) * (1 - a_wall)), min(h, (int(down[-1]) + 1) * f) if len(down) else 0


def find_sky(lab, text):
    """how much each pixel is blue sky; the pale rim that phones sharpen along leaves goes with the sky"""
    L, b = lab[..., 0], lab[..., 2]
    h, w = L.shape
    reach = max(11, round(min(h, w) / 105))                                  # JPEG's colour blocks are 16 px at any size
    pale = f32(ramp(L, 50, 66) * ramp(-b, -6, 0))
    clear = np.maximum(pale, f32(ramp(-b, 10, 18) * ramp(L, 42, 54)))         # deep blue is open sky as well
    gap = 1 - ramp(wide_blur(clear, reach * 0.6), 0.72, 0.96)                 # 1 = bright specks between leaves
    around = wide_blur(wide_blur(b * pale, reach) / np.maximum(wide_blur(pale, reach), 0.02), reach * 0.5)
    L_, b_ = blur(L, 1) * (1 - gap) + L * gap, blur(b, 1) * (1 - gap) + around * gap
    start = 7 - 8 * ramp(L_, 66, 86)                                          # a pale horizon counts, a bluish wall does not
    # sunlit tiles or a gold rim beside the sky are not sky, however bright; their outermost 2 px go with the sky, or they
    # would be left as a pale line
    n = 2 * max(1, round(2 * min(h, w) / 1152)) + 1
    own = 1 - blur(cv2.erode(f32(ramp(blur(b, 1), *WARM)), np.ones((n, n), np.uint8)), 0.7)
    # a turquoise sign is not sky, and neither is anything inside a content box: neither may feed the sky's gradient
    allowed = ramp(blur(lab[..., 1], 1), -20, -13) * own * (1 - text)
    blue = f32(ramp(-b_ - start, 0, 9) * ramp(L_, 50, 70) * allowed)
    k = max(1, round(min(h, w) / 290))
    near = blur(cv2.dilate(blue, np.ones((2 * k + 1, 2 * k + 1), np.uint8)), 1)
    wide = np.clip(blur(f32(blur(f32((L > 60) & (blue < 0.4)), k * 0.8) > 0.97), k) * 5, 0, 1)      # a white wall is no rim
    sky = np.clip(np.maximum(blue, near * ramp(L, 34, 56) * ramp(-b, -5, 0) * (1 - wide)), 0, 1) * own * (1 - text)
    # a shaded white wall is as blue as a pale horizon: only what lies near open sky is sky
    open_sky, horizon = real_sky(f32(((blue > 0.8) | ((blue > 0.3) & (b_ < -16))) & (gap < 0.3)), reach)   # pale and bright, or deep blue
    if open_sky is None:
        return None
    whole, place, clear_of, end = one_sky(lab, open_sky, ramp(blur(lab[..., 1], 1), -20, -13) * (1 - text), reach)
    above = 1 - ramp(np.arange(h, dtype=np.float32), max(horizon, end) + reach, max(horizon, end) + 3 * reach)[:, None]
    blue = blue * f32(above > 0.5)
    open_sky = np.maximum(open_sky, f32(place > 0.5))
    beside = np.clip(wide_blur(open_sky, reach * 7) * 60, 0, 1) * above
    sky = np.maximum(sky * beside, whole * above * (1 - text)) * clear_of
    return {'sky': f32(sky), 'blue': blue, 'open': open_sky, 'beside': beside, 'reach': reach}


def deepen(clear, gain):
    """A clear sky that gets darker gets bluer, it does not turn grey like an overcast one - and G's drafts of one photo
    differ a lot here (2026-12-26 garden: saturation 149, 86 and 80). clear is the photo's own open sky, smooth; the same
    colour pushed to the new brightness with a power curve is what a clear sky would look like. G's tone moves towards it
    as far as SKY_DEPTH asks, but not beyond SKY_VIVID or the photo's own saturation, whichever is higher. A sky that is
    nearly white in the photo is not made blue."""
    tone = np.clip(clear * gain, 1e-4, None)
    own = saturation(clear)
    grey, limit = (tone @ LUMA)[..., None], np.maximum(SKY_LIMIT, own)
    keep = np.ones(tone.shape[:2], np.float32)
    for _ in range(4):                                    # towards grey until the saturation fits
        now = saturation(grey + (tone - grey) * keep[..., None])
        if not (now > limit).any():
            break
        keep *= np.clip(limit / np.maximum(now, 1e-3), 0, 1)
    tone = grey + (tone - grey) * keep[..., None]
    before, after = np.clip(clear @ LUMA, 1e-3, 0.98), np.clip(tone @ LUMA, 1e-3, 0.98)
    power = np.clip(np.log(after) / np.log(before), 1, 4)[..., None]
    deep = np.clip(clear, 1e-4, 1) ** power
    deep = deep * (after / np.maximum(deep @ LUMA, 1e-4))[..., None]
    now, full = saturation(tone), saturation(deep)
    depth = SKY_DEPTH * ramp(own, 0.08, 0.24)
    wanted = np.minimum(own + depth * np.maximum(full - own, 0), np.maximum(SKY_VIVID, own))
    k = np.clip((wanted - now) / np.maximum(full - now, 1e-3), 0, 1)[..., None]
    return (tone * (1 - k) + deep * k) / np.maximum(clear, 1e-4)


def lay_sky(photo, look, L0, L, share, found):
    """what G did to the blue, as one broad gradient (robust fit of 1, x, y; never extrapolated), laid on the photo's sky"""
    h, w = L0.shape
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    x, y = x / w, y / h
    m = (found['blue'] > 0.8) & ((np.arange(w) % 3 == 0)[None, :]) & ((np.arange(h) % 3 == 0)[:, None])
    basis = np.stack([np.ones_like(x), x, y], -1)
    inside = np.stack([np.ones_like(x), np.clip(x, *np.percentile(x[m], [1, 99])), np.clip(y, *np.percentile(y[m], [1, 99]))], -1)
    lifted = at_brightness(look, L, L + share * np.maximum(L0 - L, 0))
    change = np.log(np.maximum(lifted, 1e-4) / np.maximum(photo, 1e-4))
    fit = []
    for c in range(3):
        v, q, weight = change[..., c][m], basis[m], np.ones(int(m.sum()), np.float32)
        for _ in range(5):
            k = np.linalg.lstsq(q * weight[:, None], v * weight, rcond=None)[0]
            e = np.abs(v - q @ k)
            weight = 1 / np.sqrt(1 + (e / (1.5 * np.median(e) + 1e-3)) ** 2)
        fit.append(np.clip(inside @ k, *np.percentile(v, [10, 90])))
    gain = np.exp(np.stack(fit, -1))
    gain = gain * np.maximum(1, SKY_MIN / np.maximum((gain @ LUMA)[..., None], 1e-3))
    # rims and gaps show the same sky as the open part next to them
    n = np.clip(wide_blur(found['open'], 10) * 20, 0, 1)[..., None]
    f = found['beside'][..., None]
    clear = masked_mean(photo, found['open'], found['reach'] * 7)
    gain = deepen(clear, gain)
    base = masked_mean(photo, found['open'], 10) * n + (clear * f + photo * (1 - f)) * (1 - n)
    ratio = photo / np.maximum(base, 1e-4)
    ratio = np.where(ratio > 1, ratio ** (1 - 0.7 * np.maximum(n, f)), ratio)
    return base * ratio * gain


class Pictures:
    """v1.6.9: the photo, G's draft and the look, with everything the rules read from them that does not depend on the sign
    boxes. look_route.py finishes one photo up to three times with other boxes; this part is worked out once."""

    def __init__(self, original, draft, looked):
        self.original, self.draft, self.looked = original, draft, looked
        self.photo, self.look = to_linear(original), to_linear(looked)
        self.lab0, self.lab1 = lin_to_lab(self.photo), lin_to_lab(self.look)

    @cached_property
    def aligned(self):
        """G's draft on the photo's pixels, in linear light; None when it cannot be lined up"""
        h, w = self.original.shape[:2]
        H, _ = register(self.original, self.draft)
        if H is None or not np.isfinite(H).all():
            return None
        return to_linear(cv2.warpPerspective(self.draft, H, (w, h), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                                             borderMode=cv2.BORDER_REPLICATE))

    @cached_property
    def lab_aligned(self):
        return lin_to_lab(self.aligned)

    @cached_property
    def agree(self):
        """rule 2: where G drew what is in the photo"""
        if self.aligned is None:
            return np.zeros(self.lab0.shape[:2], np.float32)
        return confidence(self.lab0[..., 0], self.lab_aligned[..., 0])

    @cached_property
    def smooth(self):
        return np.stack([blur(self.lab0[..., c], 3) for c in range(3)], -1)

    @cached_property
    def chroma(self):
        return np.hypot(self.lab0[..., 1], self.lab0[..., 2])

    @cached_property
    def tint(self):
        return wide_blur(f32(self.chroma), 6)

    @cached_property
    def warm(self):
        """sunlit warm stone and wood"""
        lab = self.lab0
        return ramp(blur(lab[..., 2], 2), 3, 12) * ramp(blur(lab[..., 1], 2), -7, -1) * ramp(blur(lab[..., 0], 2), 40, 56)

    @cached_property
    def wall(self):
        """a lit surface, not the reflection of a lamp on a vase"""
        return ramp(wide_blur(self.warm, min(self.warm.shape) / 50), 0.45, 0.75)

    @cached_property
    def dark(self):
        return ramp(blur(self.lab0[..., 0], 1.5), *DARK)

    @cached_property
    def vivid(self):
        return blur(f32(saturation(self.photo)), 4)


def finish(original, draft, looked, boxes=(), pictures=None):
    """original, draft (G) and looked (look_transfer's result): sRGB 0-1. boxes: around signs and lettering, 0-1 fractions.
    pictures: Pictures(original, draft, looked), when the caller finishes the same photo more than once.
    Returns the finished picture and a report. Without a registration G's colours cannot be compared with the photo's:
    a photo that does not need the floor stays as it is, one that does is finished in its own colours."""
    h, w = original.shape[:2]
    known = pictures or Pictures(original, draft, looked)
    photo, look, lab0, lab1 = known.photo, known.look, known.lab0, known.lab1
    L0, L1 = lab0[..., 0], lab1[..., 0]
    median0, median1 = float(np.median(L0)), float(np.median(L1))
    report = {'median_original': round(median0, 1), 'median_look': round(median1, 1), 'floor': round(FLOOR * median0, 1),
              'blend': 0.0, 'lifted': median1 < FLOOR * median0}
    aligned = known.aligned
    report['registered'] = aligned is not None
    if not report['lifted']:
        if aligned is None:
            return looked, report
        out, changed, report['dark_colour_fixed'] = clean_dark(photo, aligned, look, L0, L1)
        return np.where(changed[..., None], out, looked), report

    text = np.zeros((h, w), np.float32)
    for x0, y0, x1, y1 in boxes:
        text[int(y0 * h):int(np.ceil(y1 * h)), int(x0 * w):int(np.ceil(x1 * w))] = 1
    text = np.clip(wide_blur(text, 6), 0, 1)
    # the sign and its lettering, not the near-black eaves behind it: held as well, those showed the box as a pale rectangle
    hold = (1 - SINK * ramp(wide_blur(L0, 8), 46, 60)) * ramp(blur(L0, 1.5), 6, 11)
    found = find_sky(lab0, text)
    sky = found['sky'] if found else np.zeros((h, w), np.float32)
    report['sky'] = found is not None

    # 1 and 6: brightness
    lit = ramp(blur(L0, 1.2), median0 + LIT_RAMP[0], median0 + LIT_RAMP[1]) * (1 - sky)

    def bright(share):
        curve = share + (LIT - share) * lit if share < LIT else share
        return (L1 + curve * np.maximum(L0 - L1, 0)) * (1 - text) + np.maximum(L1 + share * np.maximum(L0 - L1, 0), hold * L0) * text

    share, low, high = 0.0, 0.0, 1.0
    if median_below(bright(0.0), FLOOR * median0):
        for _ in range(18):
            share = (low + high) / 2
            low, high = (share, high) if median_below(bright(share), FLOOR * median0) else (low, share)
        share = high
    L = bright(share)
    ours, theirs = at_brightness(photo, L0, L), at_brightness(look, L1, L)

    # 2: how faithfully G drew each kind of colour - a table over the photo's colours, not a map of places
    agree, smooth = known.agree, known.smooth
    everywhere = np.ones((h, w), bool)[::2, ::2]
    table = lambda v: apply_lut(fit_lut(smooth[::2, ::2], f32(v)[::2, ::2, None], everywhere), smooth)[..., 0]
    use = np.clip((table(agree * (1 - sky)) / np.maximum(table(1 - sky), 0.05) - FAITHFUL[0]) / FAITHFUL[1], 0, 1)
    la, lb = lin_to_lab(np.clip(theirs, 0, 1)), lin_to_lab(np.clip(ours, 0, 1))
    apart = wide_blur(f32(np.hypot(la[..., 1] - lb[..., 1], la[..., 2] - lb[..., 2])), 6)
    chroma0, tint = known.chroma, known.tint
    # sunlit warm stone and wood always take G's light, also where G redrew the pattern of light on them
    warm = known.warm
    use = np.maximum(use, warm)
    use = use * np.minimum(1, (FAR[0] + FAR[1] * tint) / np.maximum(apart, 1e-3))
    # lifted back to the photo's brightness, G's dark amber on a golden mat or a sunlit wall would come out pink. Only the
    # hue is held: brightness and strength of colour, so G's contrast and warmth, stay as they are
    # (averaged over the warm pixels only: blue glaze beside a gold rim would turn the rim green)
    angle = lambda lab: np.arctan2(wide_blur(f32(lab[..., 2] * warm), 6), wide_blur(f32(lab[..., 1] * warm), 6))
    # all on the unclipped colour. A copy clipped at white is duller and yellower: turned itself, its border showed as a hard
    # yellow spot; measured on it, a golden mat was turned back too little (2026-12-28: 74 degrees instead of 78)
    full = lin_to_lab(theirs)
    turn = np.angle(np.exp(1j * (angle(full) - angle(lab0))))
    beyond = lambda degrees: turn - np.clip(turn, -np.deg2rad(degrees), np.deg2rad(degrees))
    coloured = ramp(tint, *COLOURED)
    wall = known.wall
    back = f32((beyond(TURN) * coloured + beyond(PALE_TURN) * ramp(tint, *PALE) * (1 - coloured) * wall) * warm)
    kept = full.copy()
    kept[..., 1] = full[..., 1] * np.cos(back) + full[..., 2] * np.sin(back)
    kept[..., 2] = full[..., 2] * np.cos(back) - full[..., 1] * np.sin(back)
    theirs = np.where((np.abs(back) > 1e-4)[..., None], np.maximum(lab_to_lin(kept), 0), theirs)
    # 4: comes after rule 2, so it wins
    use = use * known.dark
    # 3
    s0, s1 = known.vivid, blur(f32(saturation(theirs)), 4)
    limit = s0 * (VIVID[0] - (VIVID[0] - VIVID[1]) * ramp(s0, VIVID[2], VIVID[3]))
    over = wide_blur(f32(np.clip((s1 - limit) / np.maximum(s1 - s0, 1e-3), 0, 1) * (s1 > limit) * (1 - warm)), 6)
    # 6: a vivid sign does not get paler either
    pale = wide_blur(f32(np.clip((s0 - s1) / (0.05 * s0 + 1e-3), 0, 1) * ramp(s0, VIVID[2], VIVID[3])), 6) * text
    own = blur(f32(1 - use * (1 - over) * (1 - pale)), 1)[..., None]
    out = theirs * (1 - own) + ours * own

    # 5
    if found:
        out = out * (1 - sky[..., None]) + lay_sky(photo, look, L0, L1, share, found) * sky[..., None]

    if aligned is not None:
        # 7: whatever the rules above did, no colour that neither the photo nor G has (2026-12-28: green tiles, a green rim
        # on gold). Only where G drew what is in the photo, or its leaf would colour a flower. Not the sky, that is deepened
        # on purpose
        full = lin_to_lab(np.maximum(out, 0))
        miss = outside(photo, aligned, full, L0, full[..., 0], held=True, L_draft=known.lab_aligned[..., 0])
        weight = ramp(np.linalg.norm(miss, axis=-1), *FOREIGN) * agree * (1 - sky) * ramp(L, 6, 14)
        report['foreign_colour_fixed'] = round(float((weight > 0.3).mean()), 3)
        full[..., 1:] += miss * weight[..., None]
        out = np.where((weight > 0)[..., None], np.maximum(lab_to_lin(full), 0), out)

    # dark twigs against the sky: no colour specks
    lab = lin_to_lab(np.clip(out, 0, 1))
    chroma, dark = np.hypot(lab[..., 1], lab[..., 2]), 1 - ramp(lab[..., 0], 26, 40)
    keep = np.minimum(1, (chroma0 * 1.05 + 1.5) / np.maximum(chroma, 1e-3))
    lab[..., 1:] *= (1 - dark * (1 - keep))[..., None]
    turned = (lab[..., 1] * lab0[..., 1] + lab[..., 2] * lab0[..., 2]) < 0
    lab[..., 1:] *= (1 - turned * dark * np.clip((np.hypot(lab[..., 1], lab[..., 2]) - 2) / 3, 0, 1))[..., None]
    out = np.where((dark > 0)[..., None], np.maximum(lab_to_lin(lab), 0), out)

    # back into range without a change of hue; never whiter than the photo
    top, grey = strongest(out)[..., None], (out @ LUMA)[..., None]
    ceiling = np.maximum(0.955, strongest(photo)[..., None])
    k = np.where(top > ceiling, (ceiling - np.minimum(grey, ceiling)) / np.maximum(top - grey, 1e-6), 1)
    out = np.minimum(grey, ceiling) + (out - grey) * np.clip(k, 0, 1)
    out = np.clip(to_srgb(np.clip(out, 0, 1)), 0, 1)
    report.update(blend=round(share, 3), median_after=round(float(np.median(lin_to_lab(to_linear(out))[..., 0])), 1))
    return out, report


if __name__ == '__main__':
    raise SystemExit(__doc__)
