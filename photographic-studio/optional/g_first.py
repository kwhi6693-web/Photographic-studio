#!/usr/bin/env python3
"""Photographic Studio v1.6.8 - registered G-direct route."""
import argparse
import json
import shutil
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

from keep_regions import regions_of
from seamless import LIMIT, hold
import sentinel
import redraw_checks
from look_transfer import cv2, register
from pipeline import reframe_args, tool
from ps_common import blur, box, lab_to_lin, load_rgb, save_png, sky_mask, srgb_to_lab, to_srgb

SERIOUS_PHYSICS = frozenset(('halo', 'ghost_edges', 'sky_glow', 'tone_order', 'spotlight_glow'))
REDRAW_HINTS = {
    'time_shift:': redraw_checks.HINT,
    'clipping:': redraw_checks.HINT,
    'scene correspondence': '补抽第 2 张 G（只给这一张原片；提示词写明：只输出一张照片，构图与原片完全相同，不要拼图、多格、并排），'
                            '再用 --g-direct --g-draw=2 --g-prev=第1张G的文件 --redraw-reason=code:<原因> 重跑。',
    'cannot align': '补抽第 2 张 G（只给这一张原片；提示词写明：只输出一张照片，构图与原片完全相同，不要拼图、多格、并排），'
                    '再用 --g-direct --g-draw=2 --g-prev=第1张G的文件 --redraw-reason=code:<原因> 重跑。',
}
QUICK_N = 'G 有硬故障，这张由快速 N 直出交付（几秒、不用 G 的像素，效果弱于 G）。'
REFRAME_MIN_AREA = 0.75       # v1.5.0: a crop keeps at least 75 % of the frame
REFRAME_MIN_LONG_SIDE = 1000  # and the long side stays >= 1000 px (phone uploads are only ~1150 x 1500)
GHOST_RESIDUAL_LIMIT = 0.02
GHOST_LIMITATION = (
    'G 稿局部鬼影（平移复制、重影）无法自动检测，尤其是暗部重复纹理和密集枝叶；'
    'ghost_edges 窄判定只用于去除提亮暗部造成的误报。交付前需肉眼复核 1:1。'
)


def align_g(source, generated):
    """Map the generated image back to the original's grid."""
    lite = getattr(cv2, 'LITE', False)
    if lite:
        homography, score = cv2.register(source, generated)
        inliers = cv2.lite_inliers(score, 60)
    else:
        homography, inliers = register(source, generated)
        score = inliers
    ok = homography is not None and inliers >= 60 and bool(np.isfinite(homography).all())
    report = {'method': 'phase_correlation' if lite else 'ORB+RANSAC',
              'inliers_or_ncc': float(score) if lite else score, 'ok': ok}
    if not ok:
        return None, report
    height, width = source.shape[:2]
    aligned = cv2.warpPerspective(generated, homography, (width, height),
                                  flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                                  borderMode=cv2.BORDER_REPLICATE)
    # v1.5.0: where G does not reach the original's frame the border is smeared (repeated edge pixels);
    # g-direct trims that margin off at the end
    report['_coverage'] = cv2.warpPerspective(np.ones(generated.shape[:2], np.float32), homography, (width, height),
                                              flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
                                              borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    return aligned, report


def covered_rect(coverage, limit=0.999):
    """Frame-aligned rectangle inside the covered area: repeatedly drop the edge line (row or column) with the most
    uncovered pixels until none is left."""
    bad = coverage < limit
    height, width = bad.shape
    top, bottom, left, right = 0, height, 0, width
    while bottom - top > 1 and right - left > 1:
        block = bad[top:bottom, left:right]
        sides = {'top': block[0].mean(), 'bottom': block[-1].mean(), 'left': block[:, 0].mean(), 'right': block[:, -1].mean()}
        side = max(sides, key=sides.get)
        if sides[side] == 0:
            break
        if side == 'top': top += 1
        elif side == 'bottom': bottom -= 1
        elif side == 'left': left += 1
        else: right -= 1
    return left, top, right, bottom


def ghost_fields(source, edited, slope_limit):
    """Reproduce the existing check's grid and off-edge population."""
    original = srgb_to_lab(load_rgb(source))[..., 0]
    final = srgb_to_lab(load_rgb(edited))[..., 0]
    height, width = original.shape
    scale = 1024 / max(height, width)
    size = (max(16, round(width * scale)), max(16, round(height * scale)))

    def resize(luma):
        image = Image.fromarray(np.ascontiguousarray(luma, np.float32))
        return np.asarray(image.resize(size, Image.BOX), np.float32)

    light = resize(original)
    change = np.stack(np.gradient(blur(resize(final - original), 2)), axis=-1)
    source_edges = np.hypot(*np.gradient(blur(light, 2)))
    eligible = blur((source_edges > 1.2).astype(np.float32), 6) <= 0.02
    raw = eligible & (np.linalg.norm(change, axis=-1) > slope_limit)
    return light, change, eligible, raw


def local_ghost_match(light, change, raw):
    """Use signed direction and local contrast to recognize weak original edges."""
    log_light = np.log1p(np.maximum(light, 0))
    mean = box(log_light, 4)
    deviation = np.sqrt(np.maximum(box(log_light * log_light, 4) - mean * mean, 1e-12))
    structure = np.stack(np.gradient(blur(log_light, 2)), axis=-1) / deviation[..., None]
    ys, xs = np.nonzero(raw)
    sample = change[ys, xs]
    minimum_cosine = np.cos(np.deg2rad(20))
    strength = np.linalg.norm(sample, axis=-1)
    matched = np.zeros(len(xs), dtype=bool)
    h, w = raw.shape
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            neighbor = structure[np.clip(ys + dy, 0, h - 1), np.clip(xs + dx, 0, w - 1)]
            contrast = np.linalg.norm(neighbor, axis=-1)
            same_direction = (sample * neighbor).sum(axis=-1) >= minimum_cosine * strength * contrast
            matched |= (contrast > 0.10) & same_direction
    return structure, ys[~matched], xs[~matched], int(matched.sum())


def shifted_ghost_count(structure, change, ys, xs):
    """Corroborate displacement among unmatched pixels with direction-sensitive patch NCC."""
    radius = 2
    offsets = np.arange(-15, 16)
    dy, dx = np.meshgrid(offsets, offsets, indexing='ij')
    distances = dx * dx + dy * dy
    search = (distances >= 4) & (distances <= 225)
    # Include the same-position correlation in column zero as the reference.
    dy, dx = np.r_[0, dy[search]], np.r_[0, dx[search]]
    h, w = change.shape[:2]
    interior = (ys >= radius) & (ys < h - radius) & (xs >= radius) & (xs < w - radius)
    ys, xs = ys[interior], xs[interior]
    source_patches = np.lib.stride_tricks.sliding_window_view(structure, (5, 5), axis=(0, 1))
    change_patches = np.lib.stride_tricks.sliding_window_view(change, (5, 5), axis=(0, 1))
    confirmed = 0
    for start in range(0, len(xs), 64):
        y, x = ys[start:start + 64] - radius, xs[start:start + 64] - radius
        yy, xx = y[:, None] + dy, x[:, None] + dx
        valid = (yy >= 0) & (yy < h - 4) & (xx >= 0) & (xx < w - 4)
        neighbors = source_patches[np.clip(yy, 0, h - 5), np.clip(xx, 0, w - 5)].reshape(len(x), len(dx), -1)
        target = change_patches[y, x].reshape(len(x), -1)
        cross = np.einsum('bsi,bi->bs', neighbors, target)
        norm = np.einsum('bsi,bsi->bs', neighbors, neighbors) * np.einsum('bi,bi->b', target, target)[:, None]
        corr = np.where(valid, cross / np.sqrt(np.maximum(norm, 1e-12)), -1)
        peak = corr[:, 1:].max(axis=1)
        ratio = peak / np.maximum(corr[:, 0], 0.10)
        confirmed += int(((peak >= 0.80) & (ratio >= 1.25)).sum())
    return confirmed


def ghost_diagnostic(source, edited, slope_limit, residual_limit):
    light, change, eligible, raw = ghost_fields(source, edited, slope_limit)
    structure, ys, xs, amplified = local_ghost_match(light, change, raw)
    population = int(eligible.sum())
    fraction = len(xs) / population if population else 0.0
    if residual_limit is None:
        decision = 'KEEP_LEGACY_GATE'
    else:
        decision = 'FALLBACK' if fraction > residual_limit else 'PASS'
    return {'ghost_raw': int(raw.sum()), 'ghost_amplified': amplified, 'ghost_residual': len(xs),
            'ghost_shifted': shifted_ghost_count(structure, change, ys, xs),
            'ghost_eligible': population, 'ghost_residual_fraction': fraction,
            'ghost_residual_limit': residual_limit, 'ghost_decision': decision}


def physics(source, edited, ghost_residual_limit=None):
    report = tool('physics_check.py', source, edited)
    checks = report.get('checks', {})
    failed = [name for name, result in checks.items() if result.get('ok') is False]
    result = {'serious': [name for name in failed if name in SERIOUS_PHYSICS],
              'hints': [name for name in failed if name not in SERIOUS_PHYSICS]}
    if not SERIOUS_PHYSICS.issubset(checks):
        result['error'] = 'missing physics checks'
    if 'ghost_edges' in failed and 'limit' in checks['ghost_edges']:
        diagnostic = ghost_diagnostic(source, edited, checks['ghost_edges']['limit'], ghost_residual_limit)
        result['hints'].append(diagnostic)
        if diagnostic['ghost_decision'] == 'PASS':
            result['serious'].remove('ghost_edges')
    return result


def measure_drift(source_lab, generated_lab, land, darkening_thresholds):
    chroma_ratio = delta_l = None
    verdict = 'NO_NONSKY_PIXELS'
    if land.any():
        source_chroma = np.hypot(source_lab[..., 1], source_lab[..., 2])[land].mean()
        g_chroma = np.hypot(generated_lab[..., 1], generated_lab[..., 2])[land].mean()
        chroma_ratio = float(max(g_chroma, 1e-6) / max(source_chroma, 1e-6))
        delta_l = float(np.median(generated_lab[..., 0][land]) - np.median(source_lab[..., 0][land]))
        warn, limit = darkening_thresholds
        if chroma_ratio > 1.65:
            verdict = 'FALLBACK: non-sky chroma ratio'
        elif limit is not None and delta_l <= limit:
            verdict = 'FALLBACK: non-sky median darkening'
        elif warn is not None and delta_l <= warn:
            verdict = 'WARN: non-sky median darkening'
        else:
            verdict = 'PASS'
    return {'chroma_ratio_nonsky': chroma_ratio, 'dL_median_nonsky': delta_l, 'verdict': verdict}


def pixel_boxes(regions, shape):
    height, width = shape[:2]
    return [[int(x0 * width), int(y0 * height), int(np.ceil(x1 * width)), int(np.ceil(y1 * height))]
            for x0, y0, x1, y1 in (region['box'] for region in regions)]


def restore_details(source, aligned, destination, folder, regions, boxes, genre=None, check=True):
    """v1.6.8: every box is checked for a visible join. What may go is let go (released), what must stay and still shows is
    listed in `shows`: the pipeline then delivers the original's pixels with G's light, where nothing is put back."""
    from look_route import must_stay
    tool_name = 'keep_regions_content'
    if not boxes:
        return {'tool': tool_name, 'boxes': [], 'verdict': 'NO_REGIONS', 'seam_flags': [], 'kept': [], 'released': [], 'shows': []}
    regions_file = folder / 'keep.json'
    regions_file.write_text(json.dumps([{**region, 'mode': 'content', 'may_go': not must_stay(region['what'], genre)}
                                        for region in regions]),
                            encoding='utf-8')
    report = tool('keep_regions.py', source, aligned, destination, regions_file, *(() if check else ('--no-check',)))
    parts = report.get('regions') or []
    worst = max((part for part in parts if not part.get('released')), key=lambda part: part['trace'] or 0, default={})
    return {'tool': tool_name, 'boxes': boxes, 'verdict': report.get('verdict'), 'seam_flags': report.get('flags', []),
            'limit': LIMIT, 'worst': worst.get('trace'), 'worst_what': worst.get('what'),
            'kept': [part['what'] for part in parts if part['pasted'] >= .02],
            'released': [part['what'] for part in parts if part.get('released')],
            'shows': [part['what'] for part in parts if part.get('flag')],
            'traces': [{key: part[key] for key in ('what', 'pasted', 'trace', 'trace_at', 'trace_kind', 'released') if key in part}
                       for part in parts]}


def fraction(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 1:
        raise ValueError(f'{name} must be a fraction in [0, 1]')
    return float(value)


def resolve_ghost_limit(params, cli_value=None):
    """The params file (written by the agent) may only tighten; loosening needs the command line."""
    if cli_value is not None:
        return {'value': fraction(cli_value, '--ghost-residual-limit'), 'source': 'command_line'}
    settings = params.get('g_first') or {}
    if 'ghost_residual_limit' not in settings:
        return {'value': GHOST_RESIDUAL_LIMIT, 'source': 'default'}
    value = settings['ghost_residual_limit']
    if value is None:  # the strictest setting: any ghost_edges hit falls back
        return {'value': None, 'source': 'params'}
    value = fraction(value, 'g_first.ghost_residual_limit')
    if value > GHOST_RESIDUAL_LIMIT:
        return {'value': GHOST_RESIDUAL_LIMIT, 'source': 'default', 'ignored_params_value': value,
                'note': f'参数放宽被忽略：参数文件只能收紧（≤ {GHOST_RESIDUAL_LIMIT}），放宽须用命令行 --ghost-residual-limit'}
    return {'value': value, 'source': 'params'}


def run(source, generated, params, output, genre=None, *, confidence_fallback_area=None,
        darkening_thresholds=(None, None), skip_reason=None, ghost_residual_limit_cli=None,
        direct=True, draw=1, checks_only=False):
    """Process a registered G draft. Only the first draft can request a redraw.

    checks_only: stop once the draft is known to show the same scene at the same time of day (verdict G_USABLE); the
    pipeline then delivers the photo's own pixels (look_route.py, subject_light.py).

    A repeat of time shift or clipping is a hard failure on draw 2. The pipeline
    handles delivery without reusing its light or colour. Sentinels, drift and
    physics remain diagnostic, and the existing geometry and keep rules apply.
    Pass output=None to recheck eligibility without rendering a final image.
    """
    if not direct:
        raise ValueError('the non-direct g-first mode was removed in v1.6.2; use --g-direct')
    lite = getattr(cv2, 'LITE', False)
    objective_only = output is None
    regions = regions_of(params)
    ghost_setting = resolve_ghost_limit(params, ghost_residual_limit_cli)
    ghost_residual_limit = ghost_setting['value']
    restore_tool = 'keep_regions_content'   # v1.4.5: direct mode always restores with keep_regions
    steps = {
        'mode': 'g-direct',
        'g_draw': draw,
        'backend': 'cvlite' if lite else 'opencv',
        'keep': [{'what': region['what'], 'box': region['box'], 'mode': region['mode']} for region in regions],
        'ghost_residual_limit': ghost_setting,
        'museum_gate': 'fallback: museum without keep' if genre == 'museum' and not regions else 'pass',
        'align': {'method': None, 'inliers_or_ncc': None, 'ok': False},
        'precheck': {
            'check_g_output': {'verdict': 'NOT_RUN', 'structure_corr': None, 'orb_inliers': None},
            'physics_g': {'serious': None, 'hints': None},
            'drift': {'chroma_ratio_nonsky': None, 'dL_median_nonsky': None, 'verdict': 'NOT_RUN'},
            'confidence': {'low_area_outside_keep': None, 'small_flags': [], 'verdict': 'NOT_RUN'},
        },
        'restore': {'tool': restore_tool, 'boxes': [], 'verdict': 'NOT_RUN', 'seam_flags': []},
        'texture': {'strength': None, 'verdict': 'NOT_RUN'},
        'reframe': {'verdict': 'NOT_RUN'},
        'n_trim': {'verdict': 'NOT_RUN'},
        'physics_final': {'serious': None, 'hints': None},
        'degraded': [],
        'next': [],
    }

    def finish(reason=None):
        hint = next((text for key, text in REDRAW_HINTS.items() if reason and key in reason), None)
        if not objective_only and direct and hint and draw < 2:
            # v1.4.6: a failure a new draw can fix asks for one more G instead of falling back
            Path(output).unlink(missing_ok=True)
            verdict = f'REDRAW_G: {reason}'
            steps['verdict'] = verdict
            steps['next'].append(hint)
            return {'tool': 'g_first.py', 'steps': {'g_first': steps}, 'verdict': verdict,
                    'next': steps['next'], 'output': None}
        verdict = f'FALLBACK: {reason}' if reason else 'G_USABLE' if checks_only else 'CHECKED_G_DIRECT' if objective_only else 'DELIVER_G_DIRECT'
        steps['verdict'] = verdict
        if reason:
            steps['next'].append(QUICK_N)
        return {'tool': 'g_first.py', 'steps': {'g_first': steps}, 'verdict': verdict,
                'next': steps['next'], 'output': None if reason or objective_only or checks_only else str(output)}

    if steps['museum_gate'] != 'pass':
        return finish('museum without keep')
    if skip_reason:
        return finish(skip_reason)
    try:
        original, draft = load_rgb(source), load_rgb(generated)
    except (OSError, ValueError):
        return finish('cannot read source or G')
    aligned, steps['align'] = align_g(original, draft)
    coverage = steps['align'].pop('_coverage', None)
    precheck = steps['precheck']

    def check_scene():
        scene = tool('check_g_output.py', source, generated)
        precheck['check_g_output'].update({field: scene[field] for field in
                                          ('verdict', 'structure_corr', 'orb_inliers',
                                           'structure_corr_registered', 'aspect_ok', 'framing_warning')
                                          if field in scene})
        return scene.get('scene_correspondence_ok') is True

    def confirm_objective_failure(reason):
        # A clean audit cannot exclude a donor. Verify scene correspondence
        # only before an audit would exclude it on a measured hard failure.
        if objective_only and not check_scene():
            return finish('precheck: scene correspondence')
        steps['objective_failure'] = reason
        return finish(reason)

    scene_ok = objective_only or check_scene()
    if aligned is None:
        return finish('cannot align')
    report = precheck['check_g_output']
    if direct and report.get('aspect_ok') is False and isinstance(report.get('verdict'), str):
        # v1.4.6: hosts draw G at fixed sizes (2:3 for a 3:4 photo); the draft is registered onto the original, so
        # an aspect change is handled, not a warning - 2026-11-26: agents read the flag as a failure and threw
        # away finals the tool had accepted
        report['verdict'] = report['verdict'].replace(
            ' | FLAGS: ASPECT_CHANGED: check by eye that nothing important was cut or stretched', '')
        report['aspect_note'] = 'G drawn at another aspect; registered onto the original - not a problem'

    if checks_only:
        if not scene_ok:
            return finish('precheck: scene correspondence')
        shift = redraw_checks.time_shift(srgb_to_lab(original), srgb_to_lab(aligned), coverage, genre)
        steps['redraw_checks'] = {'time_shift': shift}
        return confirm_objective_failure(shift['reason']) if shift['reason'] else finish()

    with tempfile.TemporaryDirectory() as folder_name:
        folder = Path(folder_name)
        source_grid, current = folder / 'source.png', folder / 'aligned.png'
        save_png(original, source_grid, working=True)
        save_png(aligned, current, working=True)
        precheck['physics_g'] = {'serious': None, 'hints': None, 'verdict': 'SKIPPED_G_DIRECT'}
        lab_source, lab_g = srgb_to_lab(original), srgb_to_lab(load_rgb(current))
        boxes = pixel_boxes(regions, original.shape)
        if not objective_only:
            steps['too_dark'] = redraw_checks.too_dark(lab_source, lab_g, boxes)
            sky = sky_mask(lab_source[..., 0])
            precheck['drift'] = measure_drift(lab_source, lab_g, ~sky, darkening_thresholds)
            # v1.6.0: read-only sentinels (texture redraw, invented shadow detail): report and ask for a look, never stop
            try:
                precheck['sentinel'] = sentinel.measure(original, aligned, coverage)
            except Exception as error:  # a sentinel must never cost a delivery
                precheck['sentinel'] = {'verdict': f'ERROR: {error}'}
        precheck['confidence'] = {'low_area_outside_keep': None, 'small_flags': [], 'verdict': 'SKIPPED_G_DIRECT'}

        failures = []
        if not scene_ok:
            failures.append('scene correspondence')
        if precheck['drift']['verdict'].startswith('FALLBACK: '):
            precheck['drift']['verdict'] = 'REPORT: ' + precheck['drift']['verdict'].removeprefix('FALLBACK: ')
        if failures:
            return finish('precheck: ' + ', '.join(failures))
        objective = steps['redraw_checks'] = {
            'time_shift': redraw_checks.time_shift(lab_source, lab_g, coverage, genre),
        }
        if objective['time_shift']['reason']:
            return confirm_objective_failure(objective['time_shift']['reason'])
        if direct and precheck.get('sentinel', {}).get('flags'):
            steps['next'].append(sentinel.recheck_note(precheck['sentinel']))

        if not objective_only:
            held, area = hold(lab_source, lab_g)      # v1.6.8: a golden mat G drew brown is golden again
            steps['own_colour'] = {'changed_area': round(area, 4)}
            if area:
                current = folder / 'held.png'
                save_png(np.clip(to_srgb(lab_to_lin(held)), 0, 1), current, working=True)
        restored = folder / 'restored.png'
        steps['restore'] = restore_details(source_grid, current, restored, folder, regions, boxes, genre,
                                           check=not (objective_only or steps['too_dark']['too_dark']))    # not delivered then
        if boxes:
            if not restored.exists() or str(steps['restore']['verdict']).startswith('STOP'):
                return finish('keep restore failed')
            current = restored
        steps['texture'] = 'OFF_G_DIRECT'

        geometry = reframe_args(params.get('reframe') or {})
        if geometry:
            framed, source_framed = folder / 'framed.png', folder / 'source_framed.png'
            frame_report = tool('reframe.py', current, framed, *geometry)
            source_report = tool('reframe.py', source_grid, source_framed, *geometry)
            size = frame_report.get('output_size')
            ok = bool(size and size == source_report.get('output_size') and framed.exists() and source_framed.exists())
            steps['reframe'] = {'verdict': 'REFRAMED' if ok else 'FAILED', 'args': geometry,
                                'output_size': size, 'original_reframed_same_way': ok,
                                'area_retained': frame_report.get('area_retained'),
                                'warnings': frame_report.get('warnings', [])}
            if not ok:
                return finish('reframe failed')
            too_much = direct and ((frame_report.get('area_retained') or 1) < REFRAME_MIN_AREA
                                   or max(size) < REFRAME_MIN_LONG_SIDE)
            if too_much:
                steps['reframe']['verdict'] = ('SKIPPED_TOO_TIGHT: keeps < 75 % of the frame or long side < 1000 px; '
                                               'delivered uncropped')
            else:
                current, source_grid = framed, source_framed
        else:
            steps['reframe'] = {'verdict': 'NO_REFRAME'}

        if direct and coverage is not None:
            cover_png = folder / 'coverage.png'
            Image.fromarray(np.uint8(np.clip(coverage, 0, 1) * 255)).convert('RGB').save(cover_png)
            if steps['reframe'].get('verdict') == 'REFRAMED':
                tool('reframe.py', cover_png, folder / 'coverage_framed.png', *geometry)
                cover_png = folder / 'coverage_framed.png'
            image = load_rgb(current)
            mask = load_rgb(cover_png)[..., 0] if cover_png.exists() else np.ones(image.shape[:2])
            if mask.shape == image.shape[:2]:
                left, top, right, bottom = covered_rect(mask, 0.99)
                height, width = mask.shape
                if (left, top, right, bottom) != (0, 0, width, height):
                    trimmed_edge, source_edge = folder / 'edge.png', folder / 'source_edge.png'
                    save_png(image[top:bottom, left:right], trimmed_edge, working=True)
                    save_png(load_rgb(source_grid)[top:bottom, left:right], source_edge, working=True)
                    current, source_grid = trimmed_edge, source_edge
                steps['edge_trim'] = {'px_trimmed_left_top_right_bottom': [left, top, width - right, height - bottom],
                                      'area_retained': round((right - left) * (bottom - top) / (width * height), 4)}

        trimmed = folder / 'trimmed.png'
        trim = tool('n_trim.py', current, trimmed)
        steps['n_trim'] = {'verdict': trim.get('verdict'), 'trigger': trim.get('trigger')}
        if str(trim.get('verdict', '')).startswith('PASS') and trimmed.exists():
            current = trimmed
        elif not str(trim.get('verdict', '')).startswith(('SKIP', 'FAIL')):
            steps['degraded'].append('n_trim_not_applied')

        # Use the exact bytes checked below. reframe's generated ICC profile
        # can carry a timestamp, so serialize the already-sRGB pixels without it.
        candidate = folder / 'candidate.png'
        protected = load_rgb(current)
        reason = redraw_checks.measure_clipping(objective, load_rgb(source_grid), protected)
        if reason:
            return confirm_objective_failure(reason)
        if objective_only:
            return finish()
        if steps['too_dark']['too_dark']:
            # v1.6.8: last, so the redraw rules stay as they were. No redraw: the pipeline delivers the original's
            # pixels with this draft's light and colour instead
            steps['verdict'] = 'TOO_DARK'
            return {'tool': 'g_first.py', 'steps': {'g_first': steps}, 'verdict': 'TOO_DARK',
                    'next': steps['next'], 'output': None}
        if steps['restore'].get('shows'):
            # v1.6.8: lettering or people that cannot be put back without a trace: same way out, no redraw
            steps['verdict'] = 'KEEP_SHOWS'
            return {'tool': 'g_first.py', 'steps': {'g_first': steps}, 'verdict': 'KEEP_SHOWS',
                    'next': steps['next'], 'output': None}
        save_png(protected, candidate)
        final = steps['physics_final'] = physics(source_grid, candidate, ghost_residual_limit)
        final['verdict'] = 'REPORT_ONLY_G_DIRECT'
        shutil.copyfile(candidate, output)
        return finish()


def main():
    parser = argparse.ArgumentParser(description=__doc__, epilog=GHOST_LIMITATION)
    for name in ('source', 'g_output', 'params_json', 'out_png', 'receipt_json'):
        parser.add_argument(name)
    parser.add_argument('--genre', choices=('museum', 'night'))
    parser.add_argument('--g-direct', action='store_true', help='G-direct mode (the only mode since v1.6.2; kept for old command lines)')
    parser.add_argument('--g-draw', type=int, choices=(1, 2), default=1, help='which G draw this is (--g-direct)')
    parser.add_argument('--ghost-residual-limit', type=float, default=None,
                        help='loosen or tighten the ghost residual limit (0-1); only the user or a work order '
                             'may loosen it, and it always wins over params g_first.ghost_residual_limit, '
                             f'which may only tighten (<= {GHOST_RESIDUAL_LIMIT})')
    args = parser.parse_args()
    params = json.loads(Path(args.params_json).read_text(encoding='utf-8') or '{}')
    try:
        receipt = run(args.source, args.g_output, params, args.out_png, args.genre,
                      ghost_residual_limit_cli=args.ghost_residual_limit,
                      direct=True, draw=args.g_draw)
    except ValueError as exc:
        parser.error(str(exc))
    report = json.dumps(receipt, ensure_ascii=False, indent=1)
    Path(args.receipt_json).write_text(report, encoding='utf-8')
    print(report)


if __name__ == '__main__':
    main()
