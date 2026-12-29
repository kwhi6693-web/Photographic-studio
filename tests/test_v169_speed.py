"""v1.6.9 speed: the same picture, sooner. Nothing here may change a pixel."""
import json
import os
import sys

import numpy as np
import pytest
from PIL import Image

import look_finish
import look_transfer
import pipeline
import ps_common
from conftest import TOOLS
from test_v165 import real_g


@pytest.fixture
def no_opencv(monkeypatch):
    monkeypatch.setattr(ps_common, '_cv2', None)


def plain_box(x, r):
    """The v1.6.8 running sums, written out."""
    n = 2 * r + 1
    c = np.cumsum(np.pad(x, ((r + 1, r), (0, 0)), mode='reflect'), 0, dtype=np.float64)
    y = c[n:] - c[:-n]
    c = np.cumsum(np.pad(y, ((0, 0), (r + 1, r)), mode='reflect'), 1)
    return ((c[:, n:] - c[:, :-n]) / (n * n)).astype(np.float32)


@pytest.mark.parametrize('threads', [1, 3])
@pytest.mark.parametrize('shape', [(40, 31), (300, 700), (701, 640)])
def test_the_blur_is_the_same_to_the_last_bit(no_opencv, monkeypatch, threads, shape):
    monkeypatch.setattr(ps_common, 'CORES', threads)
    monkeypatch.setattr(ps_common, '_POOL', None)
    x = np.random.default_rng(1).random(shape, np.float32) * 100
    for r in (1, 6, 25):
        assert np.array_equal(ps_common.box(x, r), plain_box(x, r))


@pytest.mark.parametrize('name', ['to_linear', 'to_srgb', 'lin_to_lab', 'lab_to_lin'])
def test_colour_does_not_depend_on_the_number_of_cores(monkeypatch, name):
    x = np.random.default_rng(2).random((601, 500, 3), np.float32)
    formula, results = getattr(ps_common, name), []
    for threads in (1, 2, 4):
        monkeypatch.setattr(ps_common, 'CORES', threads)
        monkeypatch.setattr(ps_common, '_POOL', None)
        results.append(formula(x))
    assert all(r.dtype == np.float32 and np.array_equal(r, results[0]) for r in results)


def test_the_colour_table_reads_the_same():
    rng = np.random.default_rng(3)
    lab = np.stack([rng.random((90, 200)) * 110 - 5, *(rng.random((2, 90, 200)) * 220 - 110)], -1).astype(np.float32)
    lut = look_transfer.fit_lut(lab, rng.random((90, 200, 3)).astype(np.float32), np.ones((90, 200), bool))
    li, ai, bi = look_transfer.lut_index(lab)
    shape, corners = (look_transfer.NL, look_transfer.NA, look_transfer.NB), 0
    low = [np.floor(i).astype(int) for i in (li, ai, bi)]
    part = [i - f for i, f in zip((li, ai, bi), low)]
    for corner in np.ndindex(2, 2, 2):
        at = tuple(np.minimum(f + c, n - 1) for f, c, n in zip(low, corner, shape))
        weight = [p if c else 1 - p for p, c in zip(part, corner)]
        corners = corners + lut[at] * (weight[0] * weight[1] * weight[2])[..., None]
    assert np.array_equal(look_transfer.apply_lut(lut, lab), corners.astype(np.float32))


def test_counting_says_what_the_median_says():
    rng = np.random.default_rng(4)
    for _ in range(4000):
        x, limit = np.float32(rng.integers(0, 6, rng.integers(1, 9))), rng.integers(0, 13) / 2
        assert look_finish.median_below(x, limit) == bool(np.median(x) < limit)


def test_pictures_are_lined_up_once_and_never_mixed_up(monkeypatch):
    monkeypatch.setattr(ps_common, '_KNOWN', {})
    calls = []

    def work(a, b):
        calls.append(1)
        return a.sum() * np.eye(3), float(b.sum())
    a, b = np.ones((4, 4), np.float32), np.zeros((4, 4), np.float32)
    first, score = ps_common.once('x', work, a, b)
    first[0, 0] = 99                                  # whoever got the result may write into it
    again, _ = ps_common.once('x', work, a.copy(), b.copy())
    assert len(calls) == 1 and again[0, 0] == 16
    b[2, 2] = 1e-6                                    # one pixel, hardly different: another picture
    assert ps_common.once('x', work, a, b)[1] != score
    ps_common.once('y', work, a, b)
    assert len(calls) == 3
    for i in range(20):
        ps_common.once(i, work, a, b)
    assert len(ps_common._KNOWN) <= 4


def test_a_tool_runs_here_and_leaves_no_trace(tmp_path, monkeypatch):
    source, generated, _ = real_g('b2_10')
    monkeypatch.delenv(ps_common.WORKING_PNG, raising=False)
    monkeypatch.setattr(pipeline.subprocess, 'run', lambda *a, **k: pytest.fail('started another Python'))
    before = list(sys.argv), list(sys.path), sys.modules['__main__']
    compiled = set(TOOLS.rglob('*.pyc'))              # pytest's own imports may leave some; the tools must add none
    report = pipeline.tool('n_trim.py', source, tmp_path / 'trimmed.png')
    assert 'TOOL_ERROR' not in report['verdict']
    assert pipeline.tool('check_g_output.py', source, generated)['scene_correspondence_ok']
    assert (list(sys.argv), list(sys.path), sys.modules['__main__']) == before
    assert ps_common.WORKING_PNG not in os.environ
    assert set(TOOLS.rglob('*.pyc')) == compiled


def test_a_tool_that_fails_here_gets_its_own_process(tmp_path, monkeypatch):
    seen = []
    real = pipeline.subprocess.run
    monkeypatch.setattr(pipeline.subprocess, 'run', lambda *a, **k: seen.append(a[0]) or real(*a, **k))
    source, _, _ = real_g('b2_10')
    report = pipeline.tool('reframe.py', source, tmp_path / 'x.png', '--box', '0,0,1.2,1')
    assert len(seen) == 1 and report['verdict'].startswith('TOOL_ERROR') and 'box must lie inside the frame' in report['stderr']


def test_only_pictures_between_two_steps_are_stored_loosely(tmp_path, monkeypatch):
    monkeypatch.delenv(ps_common.WORKING_PNG, raising=False)
    picture = ps_common.load_rgb(real_g('b2_10')[0])
    ps_common.save_png(picture, tmp_path / 'user.png')
    ps_common.save_png(picture, tmp_path / 'step.png', working=True)
    Image.fromarray(np.uint8(np.rint(picture * 255))).save(tmp_path / 'plain.png')
    assert (tmp_path / 'user.png').read_bytes() == (tmp_path / 'plain.png').read_bytes()
    assert (tmp_path / 'step.png').stat().st_size > (tmp_path / 'user.png').stat().st_size
    assert np.array_equal(np.asarray(Image.open(tmp_path / 'step.png')), np.asarray(Image.open(tmp_path / 'user.png')))
