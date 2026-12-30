#!/usr/bin/env python3
"""Photographic Studio v1.7.0 - look route: every output pixel is the ORIGINAL's, re-toned with G's light and colour
(look_transfer.py), then the brief's crop and highlight trim. Nothing G drew reaches the photo.
Used by pipeline.py --g-direct, never by hand, for every photo with a usable draft (v1.7.0; verdict main route), and:
  * straight after either G draw when the original is very dark (median L* < 15 and more than 60 % of the frame below
    L* 20 - the same test as quick_n.py's underexposed branch) or the keep boxes cover more than 40 % of the frame
    (an exhibit that fills the picture: G direct would paste most of it back anyway);
  * when G direct fails for good (draw 2, or any other hard failure), before quick N;
  * v1.6.8: when the G direct photo would have been far too dark (g_first.too_dark), or when lettering or people put back
    into it would show as pasted (g_first.restore.shows): here nothing is pasted.
Keep boxes: every pixel here is the original's, so a box needs no protection of its own and changes nothing, except around
lettering (is_sign), which look_finish.py keeps from getting darker. After a lift every box is measured (keep_edges): a
sign box whose edge can be seen (seamless.LIMIT) is let go, and a photo with a visible patch is not delivered.
2026-11-26 regression (photos 02 glass sunflower, 03 lantern eaves; both G draws rejected): this route beat the quick N
that was delivered on both; the sentinels on its output read 1.02-1.17 (G direct drafts 1.59-1.66 texture, 2.40-4.04
dark detail). With two G drafts it uses the one whose own texture sentinel is lower.
Dark floor (look_finish.py since v1.6.8): look_transfer may deepen a hazy backlit frame a lot (03: median L* 7.2 -> 3.1,
the lattice sank into black). The result's median L* is kept at no less than 55 % of the original's, without greying it.
v1.6.6: night scenes and very dark originals use night transfer; crops must meet the quick N limits.
Own colour (seamless.hold, as on the main route): the very last step of every photo that leaves here, lifted or not
(2026-12-27: without a lift a golden mat came out pink). It comes after the redraw checks: a sky G turned from day to
sunset must be turned down, not coloured back.
Pure numpy + Pillow apart from look_transfer.py itself (OpenCV or the cvlite stand-in). About 10-20 s.
"""
import re
import tempfile
from pathlib import Path
import numpy as np

import photo_grade
import subject_light
from keep_regions import regions_of
from g_first import align_g
from look_finish import Pictures, finish
from ps_common import lab_to_lin, load_rgb, save_png, srgb_to_lab, to_srgb
from pipeline import reframe_args, tool
from quick_n import MIN_AREA, MIN_LONG_SIDE
from redraw_checks import EDGE_STOP, check_candidate, keep_edges
from seamless import HOLD_AREA, LIMIT, hold, norm

DARK_MEDIAN, DARK_L, DARK_SHARE = 15.0, 20.0, 0.60
KEEP_AREA_MAX = 0.40
SIGN = re.compile('[匾額额碑籤签]|[联聯](?![合排系接])|牌(?![坊楼樓])|(?<!十)字|[标標][识識志誌牌语語]|印章|[贴貼][纸紙]|海[报報]|[横橫]幅|幌子|店招|[门門][头頭]|菜[单單]|[价價][格目]|[中英外日韩韓]文|文案|'
                  '[图圖圆圓商][标標]|'
                  r'\b(signs?|signage|signboards?|text|letter(s|ing)?|plaques?|captions?|labels?|logos?|inscriptions?|'
                  r'couplets?|banners?|posters?|menus?|prices?)\b', re.I)


PERSON = re.compile(r'人(?!造|工|字)|[脸臉]|[游遊]客|[孩童]|僧|和尚|'
                    r'\b(persons?|people|faces?|man|men|wom[ae]n|child(ren)?|kids?|visitors?|tourists?|monks?|portraits?)\b', re.I)


def is_sign(what):
    """Does the brief's own description of a keep box name a sign or lettering?"""
    return bool(SIGN.search(what or ''))


def must_stay(what, genre=None):
    """v1.6.8: may the photo's own pixels never be given up here? Lettering and people come out wrong when G draws them, and
    in a museum the exhibit is the point. Anything else (a twig, fruit) may stay as G drew it when putting it back shows."""
    return genre == 'museum' or is_sign(what) or bool(PERSON.search(what or ''))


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


def without_a_trace(render, original, signs):
    """(picture, report, signs let go). render(boxes) keeps lettering from getting darker than in the photo. Where everything
    around a sign got darker, that shows as a bright box: such a sign follows its surroundings instead."""
    finished, report = render([sign['box'] for sign in signs])
    shows = lambda edges: [sign for sign, edge in zip(signs, edges) if (edge['step'] or 0) > LIMIT]
    if not signs or not shows(keep_edges(original, finished, signs)):
        return finished, report, []
    plain, plain_report = render([])
    patch = shows(keep_edges(original, finished, signs, plain))
    if not patch:
        return finished, report, []
    kept = [sign['box'] for sign in signs if sign not in patch]
    return (*(render(kept) if kept else (plain, plain_report)), patch)


def own_colour(photo, final, report):
    """(picture, share changed): seamless.hold for everything but the sky, which has its own smooth gradient already. Holding
    patches of it left blotches in a blue sky, and a pink patch above the sun of an orange one (2026-12-30)."""
    held, area = hold(photo, final)
    if not area:
        return held, area
    if report.get('blue_sky'):
        found = subject_light.blue_sky(photo) or subject_light.fading_sky(photo)
        return (held if found is None else final + (held - final) * (1 - found[1][..., None])), area
    core = subject_light.plain_top(photo) if report.get('one_sky') else None
    if core is None:
        return held, area
    held = final + (held - final) * (1 - subject_light.outline(photo, core, max(core.shape) / 1536)[..., None])
    area = float((norm(held - final) > 3).mean())
    return (held, area) if area >= HOLD_AREA else (final, 0.0)      # too little left to be a thing: a thin line at the edge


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
        original, draft = load_rgb(source), load_rgb(chosen)
        regions = regions_of(params)
        # boxes over most of the frame are the subject itself (an exhibit), not lettering to hold at its brightness
        signs = [] if keep_area(regions) > KEEP_AREA_MAX else [region for region in regions if is_sign(region['what'])]
        aligned, alignment = align_g(original, draft)
        if aligned is not None and not subject_light.wanted(triggers(source, []).get('median_L', 0), genre):
            # dark photos and exhibits: one tone curve and a few broad colour shifts, nothing placed from G
            finished, steps['photo_grade'], patch = without_a_trace(
                lambda boxes: photo_grade.grade(original, aligned, alignment.get('_coverage'), boxes), original, signs)
            steps['photo_grade']['released'] = [sign['what'] for sign in patch]
        else:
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
            look = load_rgb(looked)
            pictures = Pictures(original, draft, look)
            finished, steps['dark_floor'] = finish(original, draft, look, [region['box'] for region in signs], pictures)
            still = signs                                          # a sign let go here is not held in the next step either
            if steps['dark_floor']['lifted'] and regions:          # without a lift the boxes play no part
                patch = []
                if any((edge['step'] or 0) > LIMIT for edge in keep_edges(original, finished, signs)):
                    # a step can be seen at the edge of a sign box: is it the box, or G's light running through the place?
                    plain, report = finish(original, draft, look, (), pictures)
                    held = keep_edges(original, finished, signs, plain)
                    patch = [sign for sign, edge in zip(signs, held) if (edge['step'] or 0) > LIMIT]
                    if patch:
                        still = [sign for sign in signs if sign not in patch]
                        kept = [sign['box'] for sign in still]
                        finished, steps['dark_floor'] = finish(original, draft, look, kept, pictures) if kept else (plain, report)
                edges = keep_edges(original, finished, regions)
                worst = max(edges, key=lambda edge: edge['step'] or 0)
                steps['keep_edges'] = {'worst': worst['step'], 'worst_what': worst['what'], 'limit': EDGE_STOP,
                                       'signs': [region['what'] for region in signs],
                                       'released': [region['what'] for region in patch], 'boxes': edges}
                if (worst['step'] or 0) > EDGE_STOP:
                    steps['keep_failure'] = f"keep box stands out: {worst['what']} {worst['step']}"
                    steps['verdict'] = 'FAILED: ' + steps['keep_failure']
                    return steps
            if aligned is not None:                 # without it the look above is a complete picture
                before = finished
                finished, steps['subject_light'], patch = without_a_trace(
                    subject_light.relighter(original, before, aligned, alignment.get('_coverage')), original, still)
                steps['subject_light']['released'] = [sign['what'] for sign in patch]
        current, source_grid = folder / 'finished.png', folder / 'source.png'
        save_png(finished, current, working=True)
        save_png(original, source_grid, working=True)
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
        protected, photo = load_rgb(current), load_rgb(source_grid)
        steps['redraw_checks'], failure = check_candidate(photo, protected, genre)
        if failure:
            steps['objective_failure'] = failure
            steps['verdict'] = 'FAILED: ' + failure
            return steps
        held, area = own_colour(srgb_to_lab(photo), srgb_to_lab(protected), steps.get('subject_light') or steps.get('photo_grade') or {})
        steps['own_colour'] = {'changed_area': round(area, 4)}
        save_png(np.clip(to_srgb(lab_to_lin(held)), 0, 1) if area else protected, output)
    steps['verdict'] = 'DELIVER_LOOK'
    return steps


if __name__ == '__main__':
    raise SystemExit(__doc__)
