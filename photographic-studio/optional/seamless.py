#!/usr/bin/env python3
"""Photographic Studio v1.6.8 - two pictures joined into one that shows no join. A library, never run by hand.
The final photo of the main route is G's picture with some places taken from the photo. The owner's rule (2026-12-27):
whatever was joined must be hard to see, zoomed in as well, on every route, not one reported spot at a time.
  follow()   the photo under G's light. Light is a factor per KIND of colour (a mat takes the change of the mat around it,
             a wall that of the wall), so shadows are neither fogged nor crushed and nothing takes its neighbour's colour
  Join       puts keep boxes back, overlapping ones as one piece: only what G really changed is replaced, so a wall G drew faithfully keeps one grain;
             the border of the box moves to where both pictures agree best (cheapest path, as in image quilting)
  trace()    the check, independent of how a box was made: a tone step, a broken line or a change of grain in the final that
             neither the photo (in the same light) nor the picture without boxes has
  hold()     a whole thing with a clear colour of its own (a golden mat) that G turned by more than TURN degrees is turned
             back, and its light may then sink by SINK L* at most
LIMIT comes from 312 random boxes on 13 real photos, looked at 1.7x: up to 2.5 the joins are hard to find, from 2.7 on
broken lines and steps can be seen. The paste used until then left 213 of the 312 above it, this one 37 on the first try;
what is still above it is let go or changes the route (keep_regions.py, g_first.py). Of the 312 one then read 3.2, seen from
the window of a neighbour that had been let go; it could not be found at 2x.
numpy + Pillow; OpenCV or cvlite. All images here are L*a*b* arrays of one size."""
import numpy as np

from ps_common import blur, lab_to_lin, lin_to_lab

LIMIT = 2.5            # trace(): above this a join can be seen
TURN, SINK = 8.0, 20.0
GRAIN = 7.0            # trace(): weight of a change of grain (seen from about 2.5 on, like the other two)
HOLD_AREA = 0.0025     # hold(): smaller places are left as G drew them, and the photo keeps exactly G's pixels


def blur3(x, r):
    return np.stack([blur(x[..., c], r) for c in range(x.shape[-1])], -1)


def norm(x):
    return np.sqrt((x * x).sum(-1))


def ramp(x, low, high):
    t = np.clip((x - low) / (high - low), 0, 1)
    return t * t * (3 - 2 * t)


def detail(lab, r):
    """local contrast of L* over about r pixels"""
    return np.sqrt(np.maximum(blur((lab[..., 0] - blur(lab[..., 0], 4)) ** 2, r), 0))


def busy(lab, k):
    """detail around a place, not counting one strong line through it: the median over a ring"""
    fine = blur(np.abs(lab[..., 0] - blur(lab[..., 0], 4)), 2 * k + 1)
    far = int(max(4, 16 * k))
    h, w = fine.shape
    p = np.pad(fine, far, mode='edge')
    return 1.6 * np.median([p[y:y + h, x:x + w] for y in (0, far, 2 * far) for x in (0, far, 2 * far)], 0)


def kinds(colours, most=9, samples=3000):
    """the main colours of a place: farthest-point start, then k-means. No random numbers."""
    flat = colours.reshape(-1, 3)
    s = flat[np.linspace(0, len(flat) - 1, min(samples, len(flat))).astype(int)].astype(np.float64)
    centres = [s.mean(0)]
    while len(centres) < most:
        distance = np.min([((s - c) ** 2).sum(1) for c in centres], 0)
        if distance.max() < 36:
            break
        centres.append(s[distance.argmax()])
    centres = np.array(centres)
    for _ in range(8):
        nearest = ((s[:, None] - centres[None]) ** 2).sum(-1).argmin(1)
        centres = np.array([s[nearest == i].mean(0) if (nearest == i).any() else c for i, c in enumerate(centres)])
    return centres.astype(np.float32)


def shares(colours, centres):
    z = -np.stack([((colours - c) ** 2).sum(-1) for c in centres], -1) / 72
    z = np.exp(z - z.max(-1, keepdims=True))
    return (z / z.sum(-1, keepdims=True)).astype(np.float32)


def follow(photo, other, r, most=9):
    """The photo with the light and colour the same kinds of colour have in `other`, as smooth fields of about r pixels.
    The fields are made at a reduced size: they hold nothing finer."""
    height, width = photo.shape[:2]
    f = max(1, min(int(r // 6), height // 2, width // 2))
    H, W = height // f * f, width // f * f
    small = lambda x: x[:H, :W].reshape(H // f, f, W // f, f, -1).mean((1, 3)) if f > 1 else x
    ys, xs = (np.clip((np.arange(n) + .5) / f - .5, 0, m - 1) for n, m in ((height, H // f), (width, W // f)))
    y0, x0 = ys.astype(int), xs.astype(int)
    y1, x1 = np.minimum(y0 + 1, H // f - 1), np.minimum(x0 + 1, W // f - 1)
    fy, fx = np.float32(ys - y0)[:, None, None], np.float32(xs - x0)[None, :, None]

    def large(z):
        top, bottom = (z[y][:, x0] * (1 - fx) + z[y][:, x1] * fx for y in (y0, y1))
        return top * (1 - fy) + bottom * fy
    even = blur3(photo, 1.5)
    # at an outline the blurred colour is neither side's, and would get the light of a third thing: a pale rim
    edge = ramp(norm(photo - even), 2, 6)[..., None]
    a, d, q = small(photo), small(other), max(2, r / f)
    centres = kinds(small(even), most)
    coarse, fine = shares(small(even), centres), shares(even + (photo - even) * edge, centres)

    def fields(trust):
        """per kind: the factor of its light, and what its colour gains"""
        for i in range(len(centres)):
            m = coarse[..., i] * trust
            mean = lambda z: blur(m * z, q) + .02 * blur(m * z, 4 * q)     # near by first; farther off where this kind is rare
            n = mean(np.ones_like(m)) + 1e-6
            k = (mean(d[..., 0]) + 16 * n) / (mean(a[..., 0]) + 16 * n)    # L* + 16 grows by a factor when light does
            yield i, k[..., None], np.stack([(mean(d[..., c]) - k * mean(a[..., c])) / n for c in (1, 2)], -1)
    # a stroke G drew somewhere else says nothing about the light on it: look once, then trust what fits
    guess = sum(coarse[..., i:i + 1] * np.concatenate([(a[..., :1] + 16) * k - 16, a[..., 1:] * k + shift], -1)
                for i, k, shift in fields(1))
    light, tint = np.zeros((height, width, 1), np.float32), np.zeros((height, width, 2), np.float32)
    for i, k, shift in fields(1 / (1 + (norm(d - guess) / 5) ** 2)):
        light += fine[..., i:i + 1] * large(k)
        tint += fine[..., i:i + 1] * large(shift)
    result = np.concatenate([(photo[..., :1] + 16) * light - 16, photo[..., 1:] * light + tint], -1).astype(np.float32)
    # nothing is darker than black: there the arithmetic leaves the colours a screen has, and noise would count as grain
    low = result[..., 0] < 6
    if low.any():
        result[low] = lin_to_lab(np.clip(lab_to_lin(result[low]), 0, 1))
        result[low, 1:] *= np.clip(result[low, :1] / 6, 0, 1)
    return result


def cheapest_path(cost):
    """One column per row, moving at most one column from row to row, with the smallest sum."""
    total = cost.copy()
    for i in range(1, len(total)):
        p = np.pad(total[i - 1], 1, constant_values=np.inf)
        total[i] += np.minimum(np.minimum(p[:-2], p[2:]), p[1:-1])
    path = [int(total[-1].argmin())]
    for i in range(len(total) - 2, -1, -1):
        low = max(0, path[-1] - 1)
        path.append(low + int(total[i, low:path[-1] + 2].argmin()))
    return np.array(path[::-1])


def window(boxes, shape, margin):
    """The window around one or more boxes, and the boxes in its pixels."""
    height, width = shape[:2]
    pixels = [(int(b[0] * width), int(b[1] * height), int(np.ceil(b[2] * width)), int(np.ceil(b[3] * height))) for b in boxes]
    x0, y0 = max(0, min(b[0] for b in pixels) - margin), max(0, min(b[1] for b in pixels) - margin)
    x1, y1 = min(width, max(b[2] for b in pixels) + margin), min(height, max(b[3] for b in pixels) + margin)
    return np.s_[y0:y1, x0:x1], [(b[0] - x0, b[1] - y0, b[2] - x0, b[3] - y0) for b in pixels]


class Join:
    """The photo's pixels for a group of keep boxes that touch, and where they go. picture * mask(...) + draft * (1 - mask)
    is the result. One picture for the whole group: two boxes over one vase must not each make their own."""
    WIDE = 2.0             # second try: the borders of a box may move twice as far out

    def __init__(self, photo, draft, boxes):
        short = min(photo.shape[:2])
        self.k, r = short / 1152, max(8, short / 45)
        k = self.k
        self.where, self.boxes = window(boxes, photo.shape, int(45 * k * self.WIDE + 2 * r))
        a, d = photo[self.where], draft[self.where]
        most = 9 + min(6, int(a[..., 0].size / photo[..., 0].size / .1))
        base = self.picture = follow(a, d, r, most)
        fine, wide = norm(blur3(base - d, 1.5)), norm(blur3(base - d, 3))
        near, around = (np.maximum(detail(base, x), detail(d, x)) for x in (4, 14))
        self.cost = np.maximum(wide / (1 + near / 4), .4 * fine / (1 + around / 3)) ** 2 + .05
        # from the photo: every stroke and detail it has, and every place where G's picture is not the photo's
        # The grain of a wall is neither: it would come back in spots
        grain = np.minimum(busy(base, k), 2)
        needed = np.maximum(np.maximum(ramp(wide, 1.2, 3.5), ramp(fine - grain, 1.2, 3.5)), ramp(detail(base, 2) - grain, 1.2, 3.4))
        self.needed = ramp(blur(needed, 2.5 * k), .05, .35)
        self.found = {}

    def inside(self, i, reach):
        """Box i with its four sides moved to the best places."""
        if (i, reach) in self.found:
            return self.found[i, reach]
        h, w = self.cost.shape
        x0, y0, x1, y1 = self.boxes[i]
        rows, columns = np.arange(h)[:, None], np.arange(w)[None]
        inside = np.ones((h, w), bool)
        for edge, size, upright, outward in ((x0, x1 - x0, True, -1), (x1, x1 - x0, True, 1),
                                             (y0, y1 - y0, False, -1), (y1, y1 - y0, False, 1)):
            limit = w if upright else h
            if (outward < 0 and edge <= 0) or (outward > 0 and edge >= limit):
                continue                                      # the box ends at the frame: no border there
            # each side may move this far in and out to find a place where the two pictures agree
            inward, out = int(np.clip(.10 * size, 3, 25 * self.k)), int(np.clip(.25 * size, 8, 45 * self.k) * reach)
            low, high = (edge - out, edge + inward) if outward < 0 else (edge - inward, edge + out)
            low, high = max(0, low), min(limit, high)
            if high - low < 2:
                continue
            path = low + cheapest_path(self.cost[:, low:high] if upright else self.cost[low:high].T)
            at, line = (columns, path[:, None]) if upright else (rows, path[None])
            inside &= at >= line if outward < 0 else at < line
        self.found[i, reach] = inside
        return inside

    def mask(self, reach):
        """reach: {index of a box: 1 or WIDE}, the boxes that are put back."""
        together = np.zeros(self.cost.shape, bool)
        for i, far in reach.items():
            together |= self.inside(i, far)
        return blur(together.astype(np.float32), max(1, 2.5 * self.k)) * self.needed


def hop(x, d, upright):
    y = np.zeros_like(x)
    if upright:
        y[d:-d] = x[2 * d:] - x[:-2 * d]
    else:
        y[:, d:-d] = x[:, 2 * d:] - x[:, :-2 * d]
    return y


def trace(photo, plain, final, box, relit=None):
    """How far the join of one box can be seen: 0 = not at all, above LIMIT = yes. `plain` is the same picture without
    any box; `relit` = the photo in that picture's light, if the caller has it (faster, but a slip in it is missed). Returns
    (strength, [x, y] of the strongest place or None, 'step' | 'line' | 'grain' | None)."""
    short = min(photo.shape[:2])
    k, r = short / 1152, max(8, short / 45)
    where, _ = window([box], photo.shape, int(60 * k + 2 * r))
    d, f = plain[where], final[where]
    worst = (0.0, None, None)
    if min(d.shape[:2]) < 48 or np.abs(f - d).max() < .4:
        return worst
    wide = max(6, 10 * k)
    near_d, plain_d, around_d = detail(d, 4), detail(d, 3), busy(d, k)
    rough = [np.abs(x[..., 0] - blur(x[..., 0], 2)) for x in (f, d)]
    soft = {radius: (blur3(f, radius), blur3(d, radius)) for radius in (3, 1)}
    base = follow(photo[where], d, r) if relit is None else relit[where]
    near = np.maximum(detail(base, 4), near_d)
    around = np.minimum(busy(base, k), around_d)
    # grain is read on plain surfaces; an outline or a stroke hardly counts, unless there is nothing else around
    plainness = 1 - .9 * ramp(np.maximum(detail(base, 3), plain_d), 1.5, 4)
    even = blur(plainness, wide)
    grain = [(blur(plainness * x, wide) / even)[..., None] for x in (rough[0], np.abs(base[..., 0] - blur(base[..., 0], 2)), rough[1])]
    coarse = blur(np.maximum(grain[1], grain[2])[..., 0], 6 * k) + .2
    seen = np.clip((blur(f[..., 0], 6 * k) + 6) / 22, .35, 1)          # near black a phone screen shows little of a step
    for kind, radius, far, hidden, gain, size in (('step', 3, 7, 1 + near / 4, 1, 5), ('line', 1, 6, 1 + around / 3, .35, 1.7),
                                                  ('grain', 0, 16, coarse, GRAIN, 20)):
        far = max(2, int(far * k))
        pictures = (soft[radius][0], blur3(base, radius), soft[radius][1]) if radius else grain
        for upright in (False, True):
            final_, base_, plain_ = (hop(x, far, upright) for x in pictures)
            # a step anywhere between the photo's own and the plain picture's own is no join
            span = plain_ - base_
            share = np.clip(((final_ - base_) * span).sum(-1) / ((span * span).sum(-1) + 1e-6), 0, 1)[..., None]
            extra = blur(norm(final_ - base_ - share * span) / hidden * gain, size * k) * seen
            rim = far + 2
            extra[:rim] = extra[-rim:] = 0
            extra[:, :rim] = extra[:, -rim:] = 0
            y, x = np.unravel_index(extra.argmax(), extra.shape)
            if extra[y, x] > worst[0]:
                worst = (float(extra[y, x]), [int(x) + where[1].start, int(y) + where[0].start], kind)
    return worst


def hold(photo, draft):
    """G's picture with the colours of whole things kept. Returns (picture, share of the frame changed); the very same
    array when there is nothing to do."""
    k = min(photo.shape[:2]) / 1152
    r, q = max(2, 7 * k), max(3, 14 * k)
    clear = ramp(norm(photo[..., 1:]), 22, 34) * ramp(photo[..., 0], 30, 45) + 1e-4      # coloured and lit in the photo
    weight = blur(clear, r)
    a, d = (np.stack([blur(clear * x[..., c], r) / weight for c in range(3)], -1) for x in (photo, draft))
    turned = np.degrees(np.arctan2(a[..., 1] * d[..., 2] - a[..., 2] * d[..., 1], (a[..., 1:] * d[..., 1:]).sum(-1)))

    def one_colour(lab):       # a thing of one colour, not leaves mixed with sky: over a wider place the hues agree
        return norm(blur3(clear[..., None] * lab[..., 1:], q)) / (blur(clear * norm(lab[..., 1:]), q) + 1e-3)
    sure = (ramp(norm(d[..., 1:]), 8, 16) * ramp(norm(a[..., 1:]), 14, 24) * ramp(blur(clear, q), .25, .55)
            * ramp(np.minimum(one_colour(photo), one_colour(draft)), .93, .985) * np.minimum(1, blur(clear, max(1, 2 * k))))
    back = -np.sign(turned) * np.maximum(np.abs(turned) - TURN, 0) * sure
    light = (d[..., 0] + np.maximum(a[..., 0] - d[..., 0] - SINK, 0) * np.clip(np.abs(back) / 6, 0, 1) + 16) / (d[..., 0] + 16)
    c, s = np.cos(np.radians(back)), np.sin(np.radians(back))
    held = np.stack([(draft[..., 0] + 16) * light - 16, (draft[..., 1] * c - draft[..., 2] * s) * light,
                     (draft[..., 1] * s + draft[..., 2] * c) * light], -1).astype(np.float32)
    area = float((norm(held - draft) > 3).mean())
    return (held, area) if area >= HOLD_AREA else (draft, 0.0)
