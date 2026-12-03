"""v1.6.7 draft gates, calibrated on real G fixtures and compared with actual v1.6.6."""
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile

import numpy as np
from PIL import Image
import pytest

import g_first
import pipeline
import sentinel
from conftest import ROOT
from ps_common import srgb_to_lab
from redraw_checks import clipping, time_shift
from test_v165 import real_g, run_pipeline

FIXTURES = ROOT / 'tests' / 'fixtures'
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


def test_time_shift_skips_warm_sky_and_known_night_or_interior():
    before, after = sample('day_to_sunset')
    for genre in ('night', 'interior', 'museum'):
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


def test_early_look_checks_palette_before_transfer(tmp_path, monkeypatch):
    before, after = sample('day_to_sunset')
    source, draft, params, out, receipt = (tmp_path / name for name in ('o.png', 'g.png', 'p.json', 'f.png', 'r.json'))
    Image.fromarray(before).save(source)
    Image.fromarray(after).save(draft)
    params.write_text(json.dumps({'keep': [{'box': [0, 0, .8, .8]}]}))
    monkeypatch.setattr(g_first, 'align_g', lambda before, after: (after, {'_coverage': np.ones(before.shape[:2])}))
    monkeypatch.setattr(sys, 'argv', ['pipeline.py', *map(str, (source, draft, params, out, receipt)),
                                      '--g-direct', '--g-draw=1'])
    assert pipeline.main() == 0
    run = json.loads(receipt.read_text())
    assert run['verdict'].startswith('REDRAW_G: time_shift: day_to_sunset')
    assert 'look' not in run['steps'] and not out.exists()


@pytest.fixture(scope='session')
def baseline(tmp_path_factory):
    output = tmp_path_factory.mktemp('v166')
    archive = subprocess.check_output(['git', 'archive', 'def4f6a', 'photographic-studio/optional'], cwd=ROOT)
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(output, filter='data')
    return output / 'photographic-studio' / 'optional' / 'pipeline.py'


@pytest.mark.parametrize('case', REAL + IMPROVE)
def test_real_g_zero_false_positives_and_v166_pixels(tmp_path, baseline, case):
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

    before, after = tmp_path / 'old.png', tmp_path / 'new.png'
    args = [*map(str, (source, draft, params))]
    old = subprocess.run([sys.executable, '-B', str(baseline), *args, str(before), *options],
                         text=True, capture_output=True, check=True)
    new = run_pipeline(*args, after, tmp_path / 'receipt.json', *options)
    old_summary = json.loads(old.stdout)['summary']
    assert old_summary['status'] == new['summary']['status']
    assert old_summary['label'] == new['summary']['label']
    for step in (new['steps'].get('look_draft_checks'), new['steps'].get('g_first', {}).get('redraw_checks')):
        if step:
            assert not step['time_shift']['reason'] and not step['clipping']['reason']
    if before.exists():
        with Image.open(before) as original, Image.open(after) as updated:
            assert original.size == updated.size and original.tobytes() == updated.tobytes()
    else:
        assert not after.exists()

    # Check the aligned draft even if the legacy route stopped at scene correspondence.
    report, failure = g_first.check_look_draft(source, draft, genre)
    assert report and failure is None
    if os.environ.get('PS_CALIBRATION_DIR'):
        path = Path(os.environ['PS_CALIBRATION_DIR']) / f'{case}.json'
        path.write_text(json.dumps({'draft': report, 'direct': new['steps'].get('g_first', {}).get('redraw_checks')}))
