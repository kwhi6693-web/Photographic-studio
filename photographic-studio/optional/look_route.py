#!/usr/bin/env python3
"""Photographic Studio v1.6.8 - look route: every output pixel is the ORIGINAL's, re-toned with G's light and colour
(look_transfer.py), then the brief's crop and highlight trim. Nothing G drew reaches the photo.
Used by pipeline.py --g-direct, never by hand. v1.6.8: the main route - every photo whose draft passes the checks of
g_first.py (user 2026-12-26: the photo must look as little AI-made as possible; what G redraws, leaves above all, does).
Before that check, and before quick N, it is also used
  * straight after either G draw when the original is very dark (median L* < 15 and more than 60 % of the frame below
    L* 20 - the same test as quick_n.py's underexposed branch) or the keep boxes cover more than 40 % of the frame;
  * when a draft fails for good (draw 2, or any other hard failure).
Keep boxes: every pixel here is the original's, so a box needs no protection of its own and changes nothing, except around
lettering (is_sign), which look_finish.py keeps from getting darker. After a lift every box is measured (keep_edges): a
sign box that would show as a patch is let go, and a photo with a visible patch is not delivered.
2026-11-26 regression (photos 02 glass sunflower, 03 lantern eaves; both G draws rejected): this route beat the quick N
that was delivered on both; the sentinels on its output read 1.02-1.17 (G direct drafts 1.59-1.66 texture, 2.40-4.04
dark detail). With two G drafts it uses the one whose own texture sentinel is lower.
Dark floor (look_finish.py since v1.6.8): look_transfer may deepen a hazy backlit frame a lot (03: median L* 7.2 -> 3.1,
the lattice sank into black). The result's median L* is kept at no less than 55 % of the original's, without greying it.
v1.6.6: night scenes and very dark originals use night transfer; crops must meet the quick N limits.
Pure numpy + Pillow apart from look_transfer.py itself (OpenCV or the cvlite stand-in). About 10-20 s.
"""
import re
import tempfile
from pathlib import Path
import numpy as np

from keep_regions import regions_of
from look_finish import finish
from ps_common import load_rgb, save_png, srgb_to_lab
from pipeline import reframe_args, tool
from quick_n import MIN_AREA, MIN_LONG_SIDE
from redraw_checks import EDGE_RETRY, EDGE_STOP, check_candidate, keep_edges

DARK_MEDIAN, DARK_L, DARK_SHARE = 15.0, 20.0, 0.60
KEEP_AREA_MAX = 0.40
SIGN = re.compile('[匾額额碑籤签]|[联聯](?![合排系接])|牌(?![坊楼樓])|(?<!十)字|[标標][识識志誌牌语語]|印章|[贴貼][纸紙]|海[报報]|[横橫]幅|幌子|'
                  r'\b(signs?|signage|signboards?|text|letter(s|ing)?|plaques?|captions?|labels?|logos?|inscriptions?|'
                  r'couplets?|banners?|posters?)\b', re.I)


def is_sign(what):
    """Does the brief's own description of a keep box name a sign or lettering?"""
    return bool(SIGN.search(what or ''))


def keep_area(regions, shape=(200, 200)):
    """Union of the keep boxes as a share of the frame (boxes in 0-1 fractions)."""
    h, w = shape
    mask = np.zeros(shape, bool)
    for region in regions or []:
        x0, y0, x1, y1 = region['box']
        mask[int(y0 * h):int(np.ceil(y1 * h)), int(x0 * w):int(np.ceil(x1 * w))] = True
    return float(mask.mean())


def triggers(source, regions):
    """Which straight-to-look rule applies to this original (computed, never judged by eye)."""
    L = srgb_to_lab(load_rgb(source))[..., 0]
    median, share = float(np.median(L)), float((L < DARK_L).mean())
    area = keep_area(regions)
    dark = median < DARK_MEDIAN and share > DARK_SHARE
    return {'median_L': round(median, 1), 'dark_share': round(share, 2), 'keep_area': round(area, 2),
            'very_dark': dark, 'large_keep': area > KEEP_AREA_MAX,
            'straight_to_look': dark or area > KEEP_AREA_MAX}


def pick(source, drafts):
    """Of the G drafts, the one whose own texture sentinel is lowest (aligned the way g_first.py aligns)."""
    if len(drafts) == 1:
        return drafts[0], []
    import sentinel
    from g_first import align_g
    original = load_rgb(source)
    scores = []
    for path in drafts:
        try:
            aligned, report = align_g(original, load_rgb(path))
            coverage = report.pop('_coverage', None)
            s = sentinel.measure(original, aligned, coverage) if aligned is not None else None
            scores.append({'g': Path(path).name, 'texture_ratio': s and s['texture_ratio'],
                           'dark_detail_ratio': s and s['dark_detail_ratio']})
        except Exception as error:
            scores.append({'g': Path(path).name, 'error': str(error)})
    usable = [(d, s) for d, s in zip(drafts, scores) if s.get('texture_ratio') is not None]
    if not usable:
        return drafts[-1], scores
    return min(usable, key=lambda item: item[1]['texture_ratio'])[0], scores


def run(source, drafts, params, output, reason, genre=None):
    steps = {'reason': reason, 'drafts': [Path(d).name for d in drafts]}
    chosen, scores = pick(source, drafts)
    steps['draft_scores'] = scores
    steps['g_used'] = Path(chosen).name
    if len(drafts) > 1:
        steps['g_used_index'] = drafts.index(chosen)
    with tempfile.TemporaryDirectory() as folder_name:
        folder = Path(folder_name)
        looked = folder / 'look.png'
        try:
            very_dark = triggers(source, [])['very_dark']
        except OSError as error:
            steps['verdict'] = f'FAILED: unreadable original: {error}'
            return steps
        night_args = ['--night'] if genre == 'night' or very_dark else []
        why = 'very_dark' if very_dark else None
        if genre == 'night':
            why = 'both' if very_dark else 'genre=night'
        report = tool('look_transfer.py', source, chosen, looked, folder / 'look.json', *night_args)
        steps['look_transfer'] = {'verdict': report.get('verdict'), 'flags': report.get('flags', [])}
        if not str(report.get('verdict', '')).startswith('DONE') or not looked.exists():
            steps['verdict'] = 'FAILED: ' + str(report.get('verdict'))
            return steps
        steps['night_mode'] = {'on': bool(night_args), 'why': why}
        original = load_rgb(source)
        regions = regions_of(params)
        # boxes over most of the frame are the subject itself (an exhibit), not lettering to hold at its brightness
        signs = [] if keep_area(regions) > KEEP_AREA_MAX else [region for region in regions if is_sign(region['what'])]
        draft, look = load_rgb(chosen), load_rgb(looked)
        finished, steps['dark_floor'] = finish(original, draft, look, [region['box'] for region in signs])
        if steps['dark_floor']['lifted'] and regions:          # without a lift the boxes play no part
            edges = keep_edges(original, finished, regions)
            patch = [region for region, edge in zip(regions, edges) if region in signs and (edge['step'] or 0) > EDGE_RETRY]
            if patch:
                kept = [region['box'] for region in signs if region not in patch]
                finished, steps['dark_floor'] = finish(original, draft, look, kept)
                edges = keep_edges(original, finished, regions)
            worst = max(edges, key=lambda edge: edge['step'] or 0)
            steps['keep_edges'] = {'worst': worst['step'], 'worst_what': worst['what'], 'limit': EDGE_STOP,
                                   'signs': [region['what'] for region in signs],
                                   'released': [region['what'] for region in patch], 'boxes': edges}
            if (worst['step'] or 0) > EDGE_STOP:
                steps['keep_failure'] = f"keep box stands out: {worst['what']} {worst['step']}"
                steps['verdict'] = 'FAILED: ' + steps['keep_failure']
                return steps
        current, source_grid = folder / 'finished.png', folder / 'source.png'
        save_png(finished, current)
        save_png(original, source_grid)
        geometry = reframe_args(params.get('reframe') or {})
        if geometry:
            framed = folder / 'framed.png'
            frame = tool('reframe.py', current, framed, *geometry)
            ok = framed.exists() and frame.get('output_size')
            steps['reframe'] = {'verdict': 'REFRAMED' if ok else 'FAILED', 'args': geometry,
                                'area_retained': frame.get('area_retained')}
            if ok:
                width, height = frame['output_size']
                # reframe.py rounds the reported area to four decimals.
                area = width * height / (original.shape[0] * original.shape[1])
                if area < MIN_AREA or max(width, height) < MIN_LONG_SIDE:
                    steps['reframe']['verdict'] = 'SKIPPED_TOO_TIGHT: delivered uncropped'
                else:
                    source_framed = folder / 'source_framed.png'
                    original_frame = tool('reframe.py', source_grid, source_framed, *geometry)
                    if original_frame.get('output_size') != frame['output_size'] or not source_framed.exists():
                        steps['verdict'] = 'FAILED: cannot match the source crop'
                        return steps
                    current, source_grid = framed, source_framed
        else:
            steps['reframe'] = {'verdict': 'NO_REFRAME'}
        trimmed = folder / 'trimmed.png'
        trim = tool('n_trim.py', current, trimmed)
        steps['n_trim'] = {'verdict': trim.get('verdict')}
        if str(trim.get('verdict', '')).startswith('PASS') and trimmed.exists():
            current = trimmed
        protected = load_rgb(current)
        steps['redraw_checks'], failure = check_candidate(load_rgb(source_grid), protected, genre)
        if failure:
            steps['objective_failure'] = failure
            steps['verdict'] = 'FAILED: ' + failure
            return steps
        save_png(protected, output)
    steps['verdict'] = 'DELIVER_LOOK'
    return steps


if __name__ == '__main__':
    raise SystemExit(__doc__)
