#!/usr/bin/env python3
"""Photographic Studio - photo grade: the photo's own pixels, toned the way a retoucher would in a raw developer.
The G draft is only read as a colour sample: one tone curve, one broad shift per colour family, how much mid-scale contrast.
No step looks at G more finely than about 5 % of the frame, so nothing G drew can reach the picture.
Used by look_route.py, never by hand, for the photos subject_light.py is not for: dark ones and exhibits.

2026-12-29: look_transfer.py carries G's light place by place, and on exhibits that left smudges round painted flowers and washed
yellow glass out (C* 73 to 39). The owner compared both on a jar and on glass flowers and chose this one. On bright gardens and
buildings it lost 0:5 to v1.6.9 in a blind test (too flat): those go through subject_light.py.
numpy + Pillow; OpenCV or cvlite. Pictures are sRGB 0..1 arrays of one size."""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from ps_common import blur, guided, lab_to_lin, srgb_to_lab, to_srgb
from subject_light import blue_sky, ramp, soft

# how far a family may move, in L*, a*, b*
LIMITS = {'neutral': (16, 2.5, 9), 'colour': (16, 11, 18), 'sky': (16, 6, 14)}
REGION, REGION_SKY, CONTRAST_REGION = .07, .06, .05        # width of the blur, as a share of the long side
HUE_TURN = np.radians(7)
CONTRAST_MAX = 1.7
SHADOW_FLOOR = .60
BOTH_REGION, BOTH_COLOUR = .03, 2.2
DARK_FLOOR = .55         # no place ends below this share of the photo's L* (the owner's limit since v1.6.3)


def broad(value, weight, sigma):
    """Weighted mean of value over a wide neighbourhood, worked out on a small copy. Fades to 0 where there is no weight."""
    height, width = value.shape
    k = max(1, min(8, min(height, width) // 50))
    size = (max(1, width // k), max(1, height // k))

    def small(x):
        return blur(np.asarray(Image.fromarray(np.float32(x)).resize(size, Image.BOX), np.float32), sigma / k)
    mean = small(value * weight) / (small(weight) + .004)
    return np.asarray(Image.fromarray(np.float32(mean)).resize((width, height), Image.BICUBIC), np.float32)


def tone_curve(L, drawn, open_, scale):
    """What G did to each tone, as one monotone curve. Shadows keep 60 % of their light, sunlit tones 96 %."""
    level, target = soft(L, 3 * scale), soft(drawn, 3 * scale)
    tones, values = np.arange(2, 99, 4, dtype=np.float64), []
    enough = 1500 * (L.size / (1152 * 1536))
    for tone in tones:
        here = open_ & (np.abs(level - tone) < 4)
        values.append(float(np.median(target[here])) if here.sum() > enough else np.nan)
    values = np.array(values)
    known = np.isfinite(values)
    if not known.any():
        return np.array([0., 100.]), np.array([0., 100.])
    values = np.interp(tones, tones[known], values[known])
    values = np.clip(values, np.maximum(tones * SHADOW_FLOOR, tones - 9), tones + 7)
    values = np.where(tones > 70, np.maximum(values, tones * .96), values)
    values = np.convolve(np.pad(values, 2, 'edge'), [.1, .2, .4, .2, .1], 'valid')
    x, y = [0.], [0.]
    for tone, value in zip(tones, values):
        y.append(float(np.clip(value, y[-1] + .6 * (tone - x[-1]), y[-1] + 1.45 * (tone - x[-1]))))
        x.append(float(tone))
    return np.array(x + [100.]), np.array(y + [100.])


def grade(original, aligned, coverage=None, signs=()):
    """(picture, report). aligned: G registered onto the photo; coverage: where G was painted; signs: boxes (0..1) of
    lettering that must not get darker than in the photo."""
    photo, draft = (srgb_to_lab(x).astype(np.float32) for x in (original, aligned))
    L = photo[..., 0]
    longest = max(L.shape)
    scale = longest / 1536
    painted = np.ones_like(L) if coverage is None else (np.asarray(coverage) > .99).astype(np.float32)
    found = blue_sky(photo)
    sky = np.zeros_like(L) if found is None else found[1]
    land = 1 - sky

    curve = tone_curve(L, draft[..., 0], (land > .5) & (painted > 0), scale)
    out = photo.copy()
    out[..., 0] = np.interp(L, *curve).astype(np.float32) * land + L * sky

    # one broad shift per colour family: greys, eight hues, blue sky
    a, b = soft(photo[..., 1], 1.5 * scale), soft(photo[..., 2], 1.5 * scale)
    coloured, hue = ramp(np.hypot(a, b), 9, 18), np.arctan2(b, a)
    families = [('neutral', (1 - coloured) * land), ('sky', sky)]
    families += [('colour', coloured * land * np.clip(np.cos(hue - at), 0, 1) ** 4) for at in np.radians(np.arange(0, 360, 45))]
    total, shift = sum(weight for _, weight in families) + 1e-3, np.zeros_like(photo)
    gaps = draft - out
    for kind, weight in families:
        if weight.mean() < .002:
            continue
        for c, limit in enumerate(LIMITS[kind]):
            gap = broad(gaps[..., c], weight * painted, (REGION_SKY if kind == 'sky' else REGION) * longest)
            shift[..., c] += weight / total * limit * np.tanh(gap / limit)
    out += shift
    # near black and near white may lose a cast (haze) but gain no tint: a tint there reads as a stain
    tint = np.maximum(ramp(L, 4, 26) * (1 - .7 * ramp(L, 88, 97)), sky)
    along = (out[..., 1:] * photo[..., 1:]).sum(-1) / ((photo[..., 1:] ** 2).sum(-1) + 1e-3)
    # a cast goes only as far as G shows less colour there too; otherwise the shadows keep the photo's own colour
    strength = [broad(np.hypot(x[..., 1], x[..., 2]), painted, .03 * longest) for x in (draft, photo)]
    least = np.clip(strength[0] / np.maximum(strength[1], .5), 0, 1)
    keep = np.maximum(np.clip(along, 0, 1), least)
    out[..., 1:] = out[..., 1:] * tint[..., None] + photo[..., 1:] * (keep * (1 - tint))[..., None]

    # what is vivid in the photo stays about as vivid, and everything keeps its hue
    own, now = np.hypot(photo[..., 1], photo[..., 2]), np.hypot(out[..., 1], out[..., 2])
    most = np.where(own > 55, own * 1.15 + 1, np.maximum(own * 1.85 + 5 * tint, 3 + 5 * tint))
    most = most * land + np.maximum(most, 42) * sky
    # and what gets lighter keeps its depth of colour (dark orange lifted without it turns mauve)
    lifted = np.clip(soft(out[..., 0], 2 * scale) / np.maximum(soft(L, 2 * scale), 4), 1, 1.6)
    strength = np.clip(now, own * np.maximum(.95 * ramp(own, 18, 40), lifted * ramp(own, 8, 16)), np.maximum(most, own))
    before, after = np.arctan2(photo[..., 2], photo[..., 1]), np.arctan2(out[..., 2], out[..., 1])
    turn = np.angle(np.exp(1j * (after - before)))
    sure = ramp(own, 5, 11) * land
    sure = np.maximum(sure, ramp(own, 1.5, 4) * (1 - ramp(L, 14, 30)) * land)     # dark areas do not drift from the photo's hue
    angle = before + np.clip(turn, -HUE_TURN, HUE_TURN) * sure + turn * (1 - sure)
    out[..., 1], out[..., 2] = strength * np.cos(angle), strength * np.sin(angle)

    # the photo's own mid-scale contrast, up to what G shows in that region: takes haze off, adds no shapes
    radius = max(4, int(.035 * longest))

    def middle(x):
        unit = np.clip(x / 100, 0, 1).astype(np.float32)
        return x - guided(unit, unit, radius, .02) * 100
    mine, theirs = middle(out[..., 0]), middle(draft[..., 0])
    energy = [broad(x * x, painted, CONTRAST_REGION * longest) + 1 for x in (mine, theirs)]
    gain = np.clip(np.sqrt(np.maximum(energy[1], 1) / np.maximum(energy[0], 1)), 1, CONTRAST_MAX)
    out[..., 0] += (gain - 1) * np.clip(mine, -25, 18) * land

    # one curve serves the whole frame: a place it leaves darker or greyer than both the photo and G gets the difference back.
    # The photo's own colour counts as deeper by as much as the place was lifted: near-black wood lifted without it turns grey
    light = [broad(x[..., 0], painted, BOTH_REGION * longest) for x in (photo, draft, out)]
    lack = np.maximum(np.minimum(light[0], light[1]) - light[2], 0) * land * painted
    colour = [broad(np.hypot(x[..., 1], x[..., 2]), painted, BOTH_REGION * longest) for x in (photo, draft, out)]
    raised = np.clip((light[2] + lack) / np.maximum(light[0], 1), 1, BOTH_COLOUR)
    faded = np.clip(np.minimum(colour[0] * raised, colour[1]) / np.maximum(colour[2], 1), 1, BOTH_COLOUR)
    out[..., 0] += lack * np.clip(L / np.maximum(light[0], 1), 0, 1.5)            # in step with the photo: black stays black
    out[..., 1:] *= (1 + (faded - 1) * land * painted * (1 - ramp(own, 8, 16)))[..., None]       # vivid places had theirs above

    # what the sun hits stays lit
    out[..., 0] += np.maximum(L * .97 - out[..., 0], 0) * ramp(L, 60, 80) * land
    out[..., 0] = np.maximum(out[..., 0], L * DARK_FLOOR)
    for x0, y0, x1, y1 in signs:
        height, width = L.shape
        box = np.zeros_like(L)
        box[int(y0 * height):int(np.ceil(y1 * height)), int(x0 * width):int(np.ceil(x1 * width))] = 1
        out[..., 0] += np.maximum(L - out[..., 0], 0) * np.clip(2 * soft(box, 5 * scale), 0, 1)
    out[..., 0] = np.clip(out[..., 0], 0, 100)
    report = {'verdict': 'DONE', 'blue_sky': round(float(sky.mean()), 3), 'contrast': round(float(gain.mean()), 2),
              'curve': [[int(x), round(float(np.interp(x, *curve)), 1)] for x in (10, 25, 50, 75, 90)],
              'median_original': round(float(np.median(L)), 1), 'median_after': round(float(np.median(out[..., 0])), 1)}
    return np.clip(to_srgb(lab_to_lin(out)), 0, 1).astype(np.float32), report


if __name__ == '__main__':
    raise SystemExit(__doc__)
