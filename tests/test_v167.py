"""v1.6.7 draft gates, calibrated on real G fixtures and compared with actual v1.6.6."""
import io
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
import tarfile

import numpy as np
from PIL import Image, ImageCms, ImageDraw, ImageOps
import pytest

import g_first
import look_route
import pipeline
import sentinel
from conftest import ROOT
from ps_common import blur, load_rgb, sky_surfaces, srgb_to_lab
from redraw_checks import clipping, time_shift
from test_v165 import real_g, run_pipeline

FIXTURES = ROOT / 'tests' / 'fixtures'
# v1.6.7 promises unchanged pixels against this v1.6.6 release on clean fixtures.
PIXEL_BASELINE_TAG = 'v1.6.6'
PIXEL_BASELINE_COMMIT = '55e9737a33d19ab82d29369e5318ddc14b83ee57'
# v1.6.8 reads the colour tag. These five originals are Display P3, so their baseline is the original
# converted to sRGB first and then processed by v1.6.7. Every other fixture keeps the v1.6.6 comparison.
P3_BASELINE_TAG = 'v1.6.7'
P3_BASELINE_COMMIT = '5e19257af28caab292c2ee36b27bc6a68987a526'
P3_CASES = {'b2_01', 'b2_02', 'b2_03', 'b2_04', '10_cafe_counter'}
REAL = sorted(folder.name for folder in (FIXTURES / 'real_g').iterdir() if folder.is_dir())
IMPROVE = sorted(path.name.removesuffix('_g.png') for path in (FIXTURES / 'improve').glob('*_g.png'))
SYNTHETIC = {
    'day_to_sunset': (188, 102, 52),
    'sunny_to_overcast': (149, 150, 151),
    'new_white': (254, 254, 254),
    'new_black': (5, 5, 5),
}


def sample(defect):
    before = np.full((240, 320, 3), 125, dtype=np.uint8)
    before[:96] = (85, 163, 224)
    after = before.copy()
    block = np.s_[:96] if defect in ('day_to_sunset', 'sunny_to_overcast') else np.s_[120:220, 30:220]
    after[block] = SYNTHETIC[defect]
    return before, after


@pytest.mark.parametrize('defect', SYNTHETIC)
def test_synthetic_on_first_and_second_draw(tmp_path, monkeypatch, defect):
    before, after = sample(defect)
    source, draft, params, out, receipt = (tmp_path / name for name in ('o.png', 'g.png', 'p.json', 'f.png', 'r.json'))
    Image.fromarray(before).save(source)
    Image.fromarray(after).save(draft)
    params.write_text('{}')
    # Hold alignment and scene correspondence fixed so each synthetic isolates one gate.
    monkeypatch.setattr(g_first, 'align_g', lambda before, after: (after, {'ok': True}))
    tool = g_first.tool

    def aligned_tool(name, *args):
        if name == 'check_g_output.py':
            return {'scene_correspondence_ok': True}
        return tool(name, *args)

    monkeypatch.setattr(g_first, 'tool', aligned_tool)
    base = ['pipeline.py', *map(str, (source, draft, params, out, receipt)), '--g-direct']
    reason = ('time_shift: ' if defect in ('day_to_sunset', 'sunny_to_overcast') else 'clipping: ') + defect
    monkeypatch.setattr(sys, 'argv', [*base, '--g-draw=1'])
    out.write_bytes(b'stale')
    assert pipeline.main() == 0
    first = json.loads(receipt.read_text())
    assert first['verdict'].startswith(f'REDRAW_G: {reason}')
    assert not out.exists()
    if defect == 'new_white':
        assert first['steps']['g_first']['n_trim']['verdict'].startswith('SKIP')

    monkeypatch.setattr(sys, 'argv', [*base, '--g-draw=2', f'--g-prev={draft}', f'--redraw-reason=code:{reason}'])
    assert pipeline.main() == 0
    second = json.loads(receipt.read_text())
    assert second['verdict'] == f'DELIVER_QUICK_N (G hard failure: {reason})'
    assert 'look' not in second['steps'] and out.is_file()
    assert second['summary']['redraw_reason'] == f'code:{reason}'


def test_sentinel_note_only_records_diagnostics():
    note = sentinel.recheck_note({'flags': ['TEXTURE', 'DARK_DETAIL'], 'texture_ratio': 1.6,
                                  'texture_where': '左上', 'dark_detail_ratio': 2.8})
    assert '左上' in note and '2.8' in note and '回执第二行' in note
    assert '补抽' not in note and '硬伤' not in note


def test_clipping_ignores_existing_extremes_and_fragmented_white():
    source = np.full((240, 240, 3), .5, np.float32)
    source[:60] = 25 / 255
    source[60:120] = 225 / 255
    protected = source.copy()
    protected[:60] = 0
    protected[60:120] = 1
    protected[120::3, ::3] = 1
    checks = clipping(source, protected)
    assert checks['black_fraction'] == 0
    assert checks['white_block_fraction'] == 1 / (240 * 240)
    assert checks['reason'] is None


def test_time_shift_skips_warm_sky_and_known_night_or_museum():
    before, after = sample('day_to_sunset')
    for genre in ('night', 'museum'):
        assert time_shift(srgb_to_lab(before / 255), srgb_to_lab(after / 255), genre=genre)['sky_fraction'] is None
    assert time_shift(srgb_to_lab(after / 255), srgb_to_lab(before / 255))['sky_fraction'] < .10


def test_highlight_protection_runs_before_white_gate(tmp_path, monkeypatch):
    before, after = sample('new_white')
    after[140, 60] = 255
    source, draft, params, out, receipt = (tmp_path / name for name in ('o.png', 'g.png', 'p.json', 'f.png', 'r.json'))
    Image.fromarray(before).save(source)
    Image.fromarray(after).save(draft)
    params.write_text('{}')
    monkeypatch.setattr(g_first, 'align_g', lambda before, after: (after, {'ok': True}))
    tool = g_first.tool

    def protect(name, *args):
        if name == 'check_g_output.py':
            return {'scene_correspondence_ok': True}
        if name == 'n_trim.py':
            Image.fromarray(np.minimum(after, 251)).save(args[1])
            return {'verdict': 'PASS: highlight shoulder applied'}
        return tool(name, *args)

    monkeypatch.setattr(g_first, 'tool', protect)
    monkeypatch.setattr(sys, 'argv', ['pipeline.py', *map(str, (source, draft, params, out, receipt)),
                                      '--g-direct', '--g-draw=2', '--redraw-reason=model:塔尖'])
    assert pipeline.main() == 0
    run = json.loads(receipt.read_text())
    assert run['verdict'] == 'DELIVER_G_DIRECT'
    assert run['summary']['redraw_reason'] == 'model:塔尖'
    assert run['steps']['g_first']['redraw_checks']['clipping']['white_block_fraction'] == 0


@pytest.mark.parametrize('draw,expected', [
    (1, 'REDRAW_G: time_shift: day_to_sunset'),
    (2, 'DELIVER_QUICK_N (look candidate: time_shift: day_to_sunset)'),
])
def test_early_look_checks_finished_candidate(tmp_path, monkeypatch, draw, expected):
    before, after = sample('day_to_sunset')
    source, draft, params, out, receipt = (tmp_path / name for name in ('o.png', 'g.png', 'p.json', 'f.png', 'r.json'))
    Image.fromarray(before).save(source)
    Image.fromarray(after).save(draft)
    params.write_text(json.dumps({'keep': [{'box': [0, 0, .8, .8]}]}))
    tool = look_route.tool

    def transfer(name, *args):
        if name == 'look_transfer.py':
            assert args[1] == str(draft)
            shutil.copyfile(draft, args[2])
            return {'verdict': 'DONE'}
        return tool(name, *args)

    monkeypatch.setattr(look_route, 'tool', transfer)
    args = ['pipeline.py', *map(str, (source, draft, params, out, receipt)),
            '--g-direct', f'--g-draw={draw}']
    if draw == 2:
        args.append(f'--g-prev={source}')
    monkeypatch.setattr(sys, 'argv', args)
    assert pipeline.main() == 0
    run = json.loads(receipt.read_text())
    assert run['verdict'].startswith(expected)
    assert run['steps']['look']['redraw_checks']['time_shift']['reason'] == 'time_shift: day_to_sunset'
    assert out.exists() == (draw == 2)


@pytest.mark.parametrize('case,expected', [
    ('neutral_ceiling', None),
    ('blue_under_arch', None),
    ('cool_wall', None),
    ('vivid_blue', 'time_shift: sunny_to_overcast'),
    ('mixed_sky', 'time_shift: sunny_to_overcast'),
    ('small_blue_patch', None),
])
def test_time_shift_blue_evidence(case, expected):
    source = np.zeros((300, 500, 3), np.float32)
    source[..., 0] = 15
    if case == 'blue_under_arch':
        # A dark arch disconnects the sky from the top edge.
        source[35:135, :, :] = [70, -3, -25]
        draft = source.copy()
        draft[35:135, :, :] = [55, 25, 32]
    elif case == 'cool_wall':
        source[23:98, 42:-42, :] = [65.37, .69, -9.77]
        draft = source.copy()
        draft[23:98, 42:-42, :] = [63.19, 15.05, 27.96]
    elif case == 'vivid_blue':
        source[:75, :, :] = [57.61, 21.64, -62.27]
        draft = source.copy()
        draft[:75, :, 1:] = 0
    elif case == 'neutral_ceiling':
        source[:100, :, :] = [70, 0, 0]
        draft = source.copy()
        draft[:100, :, :] = [55, 25, 32]
    else:
        source[:100, :, :] = [70, 0, 0]
        width = 300 if case == 'mixed_sky' else 55
        source[:100, :width, 2] = -25
        draft = source.copy()
        draft[:100, :width, 2] = 0
    result = time_shift(source, draft)
    assert result['reason'] == expected
    if case in ('blue_under_arch', 'cool_wall'):
        assert result['sky_fraction'] == 0


@pytest.fixture
def dark_edge_pair(tmp_path):
    """The two real pipeline probes from PR review, recreated with synthetic pixels."""
    h, w = 768, 1152
    original = Image.new('RGB', (w, h), (14, 14, 15))
    draw = ImageDraw.Draw(original)
    rng = np.random.default_rng(49)
    for _ in range(1200):
        x, y = rng.integers([4, 175], [w - 20, h - 20])
        c = int(rng.integers(40, 191)) if x < w // 3 or y > h * 3 // 4 else int(rng.integers(7, 32))
        draw.rectangle((x, y, x + int(rng.integers(3, 14)), y + int(rng.integers(3, 14))), fill=(c, c, c))
    before = np.array(original)
    before[:94, 15:-15] = 116
    after = before.copy()
    after[:94, 15:-15] = 4
    source, draft = tmp_path / 'source.png', tmp_path / 'draft.png'
    Image.fromarray(before).save(source)
    Image.fromarray(after).save(draft)
    assert clipping(load_rgb(source), load_rgb(draft))['black_fraction'] == pytest.approx(.119, abs=.001)
    return source, draft


@pytest.mark.parametrize('draw', [1, 2])
def test_dark_look_uses_cropped_candidate_on_both_draws(tmp_path, dark_edge_pair, draw):
    source, draft = dark_edge_pair
    params = tmp_path / 'params.json'
    params.write_text(json.dumps({'reframe': {'box': [0, .14, 1, 1], 'allow_aspect_change': True}}))
    result = run_pipeline(source, draft, params, tmp_path / 'out.png', tmp_path / 'r.json',
                          '--g-direct', f'--g-draw={draw}', '--genre=night')
    assert result['verdict'] == 'DELIVER_LOOK (very dark original)'
    look = result['steps']['look']
    assert look['reframe']['verdict'] == 'REFRAMED'
    assert look['redraw_checks']['clipping']['black_fraction'] < .001


@pytest.mark.parametrize('case,reason', [
    ('b1_01', 'very dark original'),
    ('b1_05', 'G hard failure: cannot align'),
])
def test_draw_2_without_candidate_reuses_checked_draw_1(tmp_path, case, reason):
    source, previous, _ = real_g(case)
    params = tmp_path / 'params.json'
    params.write_text('{}')
    draft = tmp_path / 'flat.png'
    Image.new('RGB', (1024, 1024), (8, 8, 8)).save(draft)
    result = run_pipeline(source, draft, params, tmp_path / 'out.png', tmp_path / 'r.json',
                          '--g-direct', '--g-draw=2', f'--g-prev={previous}',
                          '--redraw-reason=model:塔尖断裂')
    assert result['verdict'] == f'DELIVER_LOOK ({reason})'
    steps = result['steps']
    if case == 'b1_01':
        assert steps['look_failed_draw_2']['g_used'] == draft.name
        assert steps['look_failed_draw_2']['verdict'].startswith('FAILED:')
    assert steps['look']['g_used'] == previous.name and steps['look']['g_used_draw'] == 1
    assert not any(check['reason'] for check in steps['look']['redraw_checks'].values())


def test_scene_failure_look_candidate_checked_after_transfer(tmp_path, monkeypatch, dark_edge_pair):
    source, draft = dark_edge_pair
    after = np.array(Image.open(draft))
    after[280:465, 430:690] = 250
    Image.fromarray(after).save(draft)
    params = tmp_path / 'params.json'
    # Keep the same source pixels used in the review and exercise the fallback entry.
    params.write_text('{}')
    monkeypatch.setattr(look_route, 'triggers', lambda *_: {'straight_to_look': False, 'very_dark': True})
    out, receipt = tmp_path / 'out.png', tmp_path / 'r.json'
    args = ['pipeline.py', *map(str, (source, draft, params, out, receipt)), '--g-direct', '--g-draw=2', '--genre=night']
    monkeypatch.setattr(sys, 'argv', args)
    assert pipeline.main() == 0
    run = json.loads(receipt.read_text())
    assert run['verdict'] == 'DELIVER_LOOK (G hard failure: precheck: scene correspondence)'
    assert 0 < run['steps']['look']['redraw_checks']['clipping']['black_fraction'] < .05

    tool = look_route.tool

    def transfer(name, *args):
        if name == 'look_transfer.py':
            shutil.copyfile(draft, args[2])
            return {'verdict': 'DONE'}
        return tool(name, *args)

    monkeypatch.setattr(look_route, 'tool', transfer)
    assert pipeline.main() == 0
    run = json.loads(receipt.read_text())
    assert run['verdict'] == 'DELIVER_QUICK_N (look candidate: clipping: new_black)'
    assert run['steps']['look']['redraw_checks']['clipping']['black_fraction'] > .05


def test_fallback_excludes_measured_bad_previous_without_reason(tmp_path, monkeypatch):
    before, bad = sample('new_black')
    source, previous, draft, params, out, receipt = (
        tmp_path / name for name in ('o.png', 'prev.png', 'g.png', 'p.json', 'f.png', 'r.json'))
    Image.fromarray(before).save(source)
    Image.fromarray(bad).save(previous)
    Image.fromarray(before).save(draft)
    params.write_text('{}')
    monkeypatch.setattr(g_first, 'align_g', lambda before, after: (after, {'ok': True}))
    direct_tool = g_first.tool

    def scene_tool(name, *args):
        if name == 'check_g_output.py':
            return {'scene_correspondence_ok': args[1] == str(previous)}
        return direct_tool(name, *args)

    monkeypatch.setattr(g_first, 'tool', scene_tool)
    look_tool = look_route.tool

    def transfer(name, *args):
        if name == 'look_transfer.py':
            assert args[1] == str(draft)
            shutil.copyfile(source, args[2])
            return {'verdict': 'DONE'}
        return look_tool(name, *args)

    monkeypatch.setattr(look_route, 'tool', transfer)
    monkeypatch.setattr(sys, 'argv', ['pipeline.py', *map(str, (source, draft, params, out, receipt)),
                                      '--g-direct', '--g-draw=2', f'--g-prev={previous}'])
    assert pipeline.main() == 0
    run = json.loads(receipt.read_text())
    assert run['verdict'].startswith('DELIVER_LOOK')
    assert run['steps']['look_excluded_drafts'] == [{'g': 'prev.png', 'reason': 'clipping: new_black'}]
    assert 'redraw_reason' not in run['summary']


def test_previous_draft_recheck_stops_before_final_render(tmp_path, monkeypatch):
    before, _ = sample('new_black')
    source, draft = (tmp_path / name for name in ('o.png', 'g.png'))
    Image.fromarray(before).save(source)
    Image.fromarray(before).save(draft)
    monkeypatch.setattr(g_first, 'align_g', lambda before, after: (after, {'ok': True}))
    tool, save = g_first.tool, g_first.save_png

    def scene_tool(name, *args):
        if name == 'check_g_output.py':
            pytest.fail('a clean eligibility recheck must skip the duplicate scene check')
        return tool(name, *args)

    def save_intermediate(pixels, path, **options):
        assert path.name != 'candidate.png'
        return save(pixels, path, **options)

    def reject_physics(*_):
        pytest.fail('eligibility recheck must skip final physics')

    monkeypatch.setattr(g_first, 'tool', scene_tool)
    monkeypatch.setattr(g_first, 'save_png', save_intermediate)
    monkeypatch.setattr(g_first, 'physics', reject_physics)
    run = g_first.run(source, draft, {}, None, draw=2)
    assert run['verdict'] == 'CHECKED_G_DIRECT' and run['output'] is None
    assert not any(check['reason'] for check in run['steps']['g_first']['redraw_checks'].values())


def test_skill_redraw_and_crop_contract():
    package = ROOT / 'photographic-studio'
    skill = (package / 'SKILL.md').read_text(encoding='utf-8')
    refs = (package / 'references' / 'reframe_rules.md').read_text(encoding='utf-8')
    manual = skill.index('跳过第 1 稿命令')
    automatic = skill.index('其余情况**：先跑第 1 稿命令')
    assert manual < automatic
    assert '只有返回 `REDRAW_G`' in skill[automatic:]
    for docs in (skill, refs):
        assert '检查范围' in docs and '最小' in docs and '总框' in docs and '放弃' in docs
        assert '必裁框' in docs and '候选' in docs
    assert '最多两个' not in refs
    assert '没有必裁框时和原图比较' in skill
    assert '否则保留必裁框' in skill


def fetch_release(output, tag, expected):
    """The package of a published release, fetched at depth 1 and checked against its pinned commit."""
    shallow = output / 'git'
    subprocess.run(['git', 'init', '--quiet', str(shallow)], check=True)
    origin = subprocess.check_output(['git', 'remote', 'get-url', 'origin'], cwd=ROOT, text=True).strip()
    tag_ref = f'refs/tags/{tag}'
    subprocess.run(['git', 'fetch', '--quiet', '--depth=1', '--no-tags', origin, f'{tag_ref}:{tag_ref}'],
                   cwd=shallow, check=True)
    commit = subprocess.check_output(['git', 'rev-parse', f'{tag_ref}^{{commit}}'], cwd=shallow, text=True).strip()
    assert commit == expected
    archive = subprocess.check_output(['git', 'archive', commit, 'photographic-studio'], cwd=shallow)
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(output, filter='data')
    return output / 'photographic-studio' / 'optional' / 'pipeline.py'


@pytest.fixture(scope='session')
def baseline(tmp_path_factory):
    return fetch_release(tmp_path_factory.mktemp('v166'), PIXEL_BASELINE_TAG, PIXEL_BASELINE_COMMIT)


@pytest.fixture(scope='session')
def baseline_v167(tmp_path_factory):
    return fetch_release(tmp_path_factory.mktemp('v167'), P3_BASELINE_TAG, P3_BASELINE_COMMIT)


def standard_srgb(source):
    """The reference conversion, written out here on purpose instead of calling the tool under test."""
    with Image.open(source) as image:
        profile = ImageCms.ImageCmsProfile(io.BytesIO(image.info['icc_profile']))
        upright = ImageOps.exif_transpose(image).convert('RGB')
    return ImageCms.profileToProfile(upright, profile, ImageCms.createProfile('sRGB'), outputMode='RGB')


def save_untagged(image, path):
    Image.fromarray(np.asarray(image)).save(path)
    return path


def assert_only_the_look_finish_changed(result, new, old, source=None):
    """v1.6.8 finishes the look route differently (look_finish.py): a photo that does not need the dark floor keeps its
    pixels but for stray dark colours; one that needs it is lifted without greying (tests/test_v168_look_finish.py).
    source: leave out the area the sky step works on, which v1.6.8 changes on purpose (tests/test_v168_sky.py)."""
    if not result['steps']['look']['dark_floor']['lifted']:
        change = np.abs(np.asarray(new.convert('RGB'), np.int16) - np.asarray(old.convert('RGB'), np.int16)).mean(-1)
        if source is not None:
            sky = sky_surfaces(srgb_to_lab(load_rgb(source))).astype(np.float32)
            assert sky.shape == change.shape
            change = change[blur(sky, 12) < .01]
        assert change.mean() < 1


@pytest.fixture(scope='session', params=REAL + IMPROVE)
def fixture_run(request, tmp_path_factory):
    case = request.param
    genre = None
    if case in IMPROVE:
        folder = FIXTURES / 'improve'
        source, draft, params = (folder / f'{case}{suffix}' for suffix in ('.jpg', '_g.png', '_gpt_params.json'))
    else:
        source, draft, params = real_g(case)
        genre = json.loads((source.parent / 'receipt.json').read_text()).get('genre')
    options = ['--g-direct', '--g-draw=1']
    if genre:
        options.append(f'--genre={genre}')
    folder = tmp_path_factory.mktemp(case)
    after = folder / 'new.png'
    inputs = list(map(str, (source, draft, params)))
    new = run_pipeline(*inputs, after, folder / 'receipt.json', *options)
    return case, inputs, options, after, new


def test_real_g_zero_false_positives(fixture_run):
    case, _, _, _, new = fixture_run
    assert new['summary']['status'] == 'DELIVER'
    reports = {route: step['redraw_checks'] for route, step in new['steps'].items()
               if 'redraw_checks' in step}
    assert reports
    for report in reports.values():
        assert not report['time_shift']['reason'] and not report['clipping']['reason']
    if os.environ.get('PS_CALIBRATION_DIR'):
        path = Path(os.environ['PS_CALIBRATION_DIR']) / f'{case}.json'
        path.write_text(json.dumps(reports))


def assert_only_the_keep_boxes_changed(new, updated, original):
    """v1.6.8 puts keep boxes back in another way (seamless.py). Everything away from them stays pixel for pixel."""
    difference = np.abs(np.asarray(updated).astype(int) - np.asarray(original).astype(int)).max(-1)
    restore, trim = new['steps']['g_first']['restore'], new['steps']['g_first'].get('edge_trim')
    left, top = trim['px_trimmed_left_top_right_bottom'][:2] if trim else (0, 0)
    assert new['steps']['g_first']['reframe']['verdict'] == 'NO_REFRAME' and difference.any()
    reach = round(100 * min(difference.shape) / 1152)       # a border may move out by 90 px of 1152, and is soft
    for x0, y0, x1, y1 in restore['boxes']:
        difference[max(0, y0 - top - reach):y1 - top + reach, max(0, x0 - left - reach):x1 - left + reach] = 0
    assert not difference.any()
    assert not restore['shows'] and not restore['released'] and restore['worst'] <= restore['limit']


def test_real_g_v166_pixels(fixture_run, baseline, baseline_v167):
    case, inputs, options, after, new = fixture_run
    before = after.with_name('old.png')
    if case in P3_CASES:
        # v1.6.8: the correct result for a Display P3 original is v1.6.7 on the converted original.
        inputs = [str(save_untagged(standard_srgb(inputs[0]), after.with_name('converted.png'))), *inputs[1:]]
        baseline = baseline_v167
    old = subprocess.run([sys.executable, '-B', str(baseline), *inputs, str(before), *options],
                         text=True, capture_output=True, check=True)
    old_summary = json.loads(old.stdout)['summary']
    assert old_summary['status'] == new['summary']['status']
    assert old_summary['label'] == new['summary']['label']
    if before.exists():
        with Image.open(before) as original, Image.open(after) as updated:
            assert original.size == updated.size
            if new['summary']['label'].startswith('原片像素'):
                assert_only_the_look_finish_changed(new, updated, original, inputs[0])
            elif new['steps']['g_first']['restore']['boxes']:
                assert_only_the_keep_boxes_changed(new, updated, original)
            else:
                assert original.tobytes() == updated.tobytes()
    else:
        assert not after.exists()
