"""Photographic Studio v1.6.8 - objective G draft checks on registered pixels."""
import numpy as np

from look_transfer import cv2
from ps_common import sky_mask, srgb_to_lab

SKY_MIN_SHARE = 0.10
BLUE_MIN_SHARE = 0.05
SKY_CHANGE_SHARE = 0.70
CLIP_SHARE = 0.05
DARK_RATIO, DARK_DROP, DARK_BLACK, DARK_CRUSHED = 0.50, 6.0, 10.0, 0.45

HINT = ('补抽第 2 张 G，沿用同一提示词；再用 --g-direct --g-draw=2 '
        '--g-prev=第1张G的文件 --redraw-reason=code:<原因> 重跑。')


def too_dark(source_lab, draft_lab, boxes=()):
    """v1.6.8: is G so much darker than the photo that its pixels must not be delivered? Median L* outside the keep
    boxes: under half of the photo's AND at least 6 lower AND (mostly near black, or under 45 % of the photo's).
    2026-12-26: three drafts of the garden photo came at 22, 35 and 40 % and none was fit to deliver; with a 30 % limit
    the third slipped through at L* 10.7. Of 17 other real drafts only b2_05 fires (35 %), the rest are at 58 % or more."""
    open_area = np.ones(source_lab.shape[:2], bool)
    for x0, y0, x1, y1 in boxes:
        open_area[y0:y1, x0:x1] = False
    if not open_area.any():
        return {'too_dark': False, 'median_original': None, 'median_g': None, 'ratio': None}
    before, after = (float(np.median(lab[..., 0][open_area])) for lab in (source_lab, draft_lab))
    ratio = after / max(before, 0.1)
    fires = ratio < DARK_RATIO and before - after >= DARK_DROP and (after < DARK_BLACK or ratio < DARK_CRUSHED)
    return {'too_dark': bool(fires), 'median_original': round(before, 1), 'median_g': round(after, 1),
            'ratio': round(ratio, 2)}


def time_shift(source_lab, draft_lab, coverage=None, genre=None):
    """Check bright, smooth blue sky connected to the top edge."""
    report = {'sky_fraction': None, 'blue_fraction': None, 'orange_fraction': None,
              'blue_to_gray_fraction': None, 'reason': None}
    if genre in ('night', 'museum'):
        return report
    L, a, b = np.moveaxis(source_lab, -1, 0)
    a_limit = np.where(b <= -30, 30, 18)
    daylight = (L >= 55) & (b <= -3) & (np.abs(a) <= a_limit)
    daylight[L.shape[0] // 2:] = False
    sky = sky_mask(L, candidate=daylight, expand_candidate=False)
    if coverage is not None:
        sky &= coverage >= 0.999
    blue = sky & (b <= -15) & (np.hypot(a, b) >= 20)
    report['sky_fraction'] = float(sky.mean())
    report['blue_fraction'] = float(blue.mean())
    if report['sky_fraction'] >= SKY_MIN_SHARE:
        _, edited_a, edited_b = draft_lab[sky].T
        orange = (edited_a >= 12) & (edited_b >= 22) & (edited_b - b[sky] >= 24)
        report['orange_fraction'] = float(orange.mean())
    if report['blue_fraction'] >= BLUE_MIN_SHARE:
        _, edited_a, edited_b = draft_lab[blue].T
        report['blue_to_gray_fraction'] = float((np.hypot(edited_a, edited_b) <= 7).mean())
    if (report['orange_fraction'] or 0) >= SKY_CHANGE_SHARE:
        report['reason'] = 'time_shift: day_to_sunset'
    elif (report['blue_to_gray_fraction'] or 0) >= SKY_CHANGE_SHARE:
        report['reason'] = 'time_shift: sunny_to_overcast'
    return report


def clipping(source, protected):
    """Measure new clipping in 8-bit luma on the final frame, after highlight protection."""
    weights = np.array([0.299, 0.587, 0.114], dtype=np.float32)
    before = np.rint((source @ weights) * 255)
    after = np.rint((protected @ weights) * 255)
    black = float(((before > 40) & (after <= 5)).mean())
    white_mask = (before < 225) & (after >= 252)
    white = 0.0
    if white_mask.any():
        _, _, stats, _ = cv2.connectedComponentsWithStats(white_mask.astype(np.uint8))
        white = float(stats[1:, 4].max() / white_mask.size)
    kinds = [kind for kind, share in (('new_black', black), ('new_white', white)) if share > CLIP_SHARE]
    return {'black_fraction': black, 'white_block_fraction': white,
            'reason': 'clipping: ' + ', '.join(kinds) if kinds else None}


def measure_clipping(steps, source, protected):
    steps['clipping'] = clipping(source, protected)
    return steps['time_shift']['reason'] or steps['clipping']['reason']


def check_candidate(source, protected, genre):
    """Measure an already cropped, highlight-protected look against its source grid."""
    steps = {'time_shift': time_shift(srgb_to_lab(source), srgb_to_lab(protected), genre=genre)}
    return steps, measure_clipping(steps, source, protected)
