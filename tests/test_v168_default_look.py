"""v1.6.8: the main route delivers the original's own pixels with the draft's light and colour. What the draft drew is
never delivered; its checks and the redraw rules stay as they were."""
import json
import sys

import numpy as np
import pytest

import g_first
import look_route
import pipeline
from ps_common import blur, load_rgb, srgb_to_lab
from test_g_first import real_g
from test_v165 import run_pipeline


def fine(photo):
    L = srgb_to_lab(photo)[..., 0]
    return L - blur(L, 2)


@pytest.mark.parametrize('case', ['b1_04', 'c1_05'])
def test_the_fine_detail_of_the_photo_is_the_originals(tmp_path, case):
    source, draft, _ = real_g(case)
    params, out = tmp_path / 'p.json', tmp_path / 'o.png'
    params.write_text('{}')
    result = run_pipeline(source, draft, params, out, tmp_path / 'r.json', '--g-direct', '--g-draw=1')
    assert result['verdict'] == 'DELIVER_LOOK (default)' and result['next'] == []
    assert result['summary']['label'] == '原片像素 + G 光色' and result['summary']['missing'] == []
    assert result['steps']['g_first']['verdict'] == 'DRAFT_OK' and result['steps']['look']['g_used'] == draft.name
    original, final = load_rgb(source), load_rgb(out)
    redrawn, _ = g_first.align_g(original, load_rgb(draft))
    assert final.shape == original.shape
    like = lambda other: np.corrcoef(fine(final).ravel(), fine(other).ravel())[0, 1]
    assert like(original) > .9 and like(original) > like(redrawn) + .05


def main_route(monkeypatch, tmp_path, looked, draw):
    source, draft, _ = real_g('b1_04')
    params, out, receipt = tmp_path / 'p.json', tmp_path / 'o.png', tmp_path / 'r.json'
    params.write_text('{}')
    monkeypatch.setattr(g_first, 'run', lambda *a, **k: {
        'verdict': 'DRAFT_OK', 'next': [], 'output': None, 'steps': {'g_first': {'mode': 'g-direct'}}})
    monkeypatch.setattr(look_route, 'run', lambda *a, **k: looked)
    monkeypatch.setattr(sys, 'argv', ['pipeline.py', *map(str, (source, draft, params, out, receipt)), '--g-direct', f'--g-draw={draw}'])
    assert pipeline.main() == 0
    return json.loads(receipt.read_text()), out


@pytest.mark.parametrize('draw', [1, 2])
def test_a_hard_fault_in_the_finished_photo_asks_for_one_more_draft_then_falls_back(tmp_path, monkeypatch, draw):
    fault = 'clipping: new white area'
    result, out = main_route(monkeypatch, tmp_path, {'verdict': 'FAILED: ' + fault, 'objective_failure': fault}, draw)
    if draw == 1:
        assert result['verdict'].startswith('REDRAW_G: ' + fault) and result['next'] and not out.exists()
    else:
        assert result['verdict'] == f'DELIVER_QUICK_N (look candidate: {fault})' and out.exists()


@pytest.mark.parametrize('draw', [1, 2])
def test_any_other_failure_is_edited_on_the_original_and_never_delivers_the_draft(tmp_path, monkeypatch, draw):
    result, out = main_route(monkeypatch, tmp_path, {'verdict': 'FAILED: x'}, draw)
    assert result['verdict'] == 'DELIVER_QUICK_N (look candidate: x)' and out.exists()
    assert result['summary']['label'] == 'N 直出'


def test_a_very_dark_draft_is_only_noted(tmp_path):
    from test_v168_look_finish import darker
    source, draft, _ = real_g('b2_10')
    params, out = tmp_path / 'p.json', tmp_path / 'o.png'
    params.write_text('{}')
    dark = darker(source, draft, tmp_path / 'dark.png')
    result = run_pipeline(source, dark, params, out, tmp_path / 'r.json', '--g-direct', '--g-draw=1')
    assert result['verdict'] == 'DELIVER_LOOK (default)' and result['next'] == [] and out.exists()
    assert result['steps']['g_first']['too_dark']['too_dark'] and result['steps']['look']['dark_floor']['lifted']
