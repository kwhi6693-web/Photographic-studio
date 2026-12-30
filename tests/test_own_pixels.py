"""2026-12-30: every bright photo is delivered as its own pixels with G's light on the subject (subject_light.py), dark ones and
exhibits on the look route through photo_grade.py. What the owner rejected must not come back."""
import json
from pathlib import Path

import numpy as np
import pytest

import photo_grade
import subject_light
from conftest import load, run_tool
from ps_common import blur, lab_to_lin, srgb_to_lab, to_srgb

REAL = Path(__file__).parent / 'fixtures' / 'real_g'


def deliver(case, tmp_path, *options, keep=()):
    folder = REAL / case
    params, out, receipt = tmp_path / 'p.json', tmp_path / 'o.png', tmp_path / 'r.json'
    params.write_text(json.dumps({'keep': list(keep)}))
    run = run_tool('pipeline.py', next(folder.glob('original.*')), folder / 'g.png', params, out, receipt, '--g-direct', '--g-draw=1', *options)
    assert run.returncode == 0, run.stderr[-500:]
    return json.loads(receipt.read_text()), load(next(folder.glob('original.*'))), load(out)


def fine(picture):
    light = srgb_to_lab(picture)[..., 0]
    return light - blur(light, 3)


@pytest.mark.parametrize('case', ['b1_05', 'b2_10', 'c1_04'])
def test_bright_photos_keep_their_own_detail(case, tmp_path):
    receipt, photo, final = deliver(case, tmp_path)
    assert receipt['verdict'] == 'DELIVER_LOOK (main route)' and receipt['summary']['label'] == '原片像素 + G 光色'
    assert 'subject_light' in receipt['steps']['look'] and photo.shape == final.shape
    assert np.corrcoef(fine(photo).ravel(), fine(final).ravel())[0, 1] > .85      # G's own drawings read 0.25-0.67


@pytest.mark.parametrize('case', ['b2_01', 'b2_04'])
def test_very_dark_photos_take_the_clean_grade(case, tmp_path):
    receipt, photo, final = deliver(case, tmp_path)
    steps = receipt['steps']['look']
    assert receipt['verdict'].startswith('DELIVER_LOOK') and 'photo_grade' in steps and 'look_transfer' not in steps
    assert np.corrcoef(fine(photo).ravel(), fine(final).ravel())[0, 1] > .85


def test_a_bright_exhibit_with_the_museum_flag_takes_the_clean_grade(tmp_path):
    receipt, _, _ = deliver('b2_08', tmp_path, '--genre=museum', keep=[{'what': '展品', 'box': [.02, .02, .98, .98], 'mode': 'content'}])
    assert 'photo_grade' in receipt['steps']['look'] and 'subject_light' not in receipt['steps']['look']


def test_a_pale_screen_is_not_taken_for_sky():
    """The jar in front of a pale screen: half of the screen was treated as sky and showed as a water stain."""
    lab = srgb_to_lab(load(next((REAL / 'b2_08').glob('original.*')))).astype(np.float32)
    assert subject_light.sky(lab).max() == 0 and subject_light.blue_sky(lab) is None


def sky_scene():
    height, width = 900, 700
    y = np.linspace(0, 1, height)[:, None] * np.ones((1, width))
    photo = np.stack([.33 + .1 * y, .56 + .1 * y, .88 + .05 * y], -1).astype(np.float32)
    draft = np.stack([.08 + .2 * y, .27 + .25 * y, .54 + .3 * y], -1).astype(np.float32)
    for picture in (photo, draft):
        picture[250:, 400:] = .05                         # a black facade
        picture[700:] = .3
    return photo, draft


def test_blue_sky_beside_a_black_facade_has_no_band_rim_or_blotch():
    photo, draft = sky_scene()
    look = draft.copy()
    look[250:700, 330:400] = [.35, .3, .6]                # the violet band the transfer left along the facade
    final, report = subject_light.relight(photo, look, draft)
    assert report['blue_sky'] > .3
    got, wanted = srgb_to_lab(final)[300:650, 60:392], srgb_to_lab(draft)[300:650, 60:392]
    assert np.abs(got - wanted).max() < 4
    across = got.mean(0)
    assert np.abs(across - across.mean(0)).max() < 1.5


def test_near_black_wood_that_is_lifted_keeps_its_colour():
    """2026-12-30: the cabinet beside the window was lifted from L* 2 to 4 without any colour and looked grey."""
    photo, _, final = wood()
    before, after = (srgb_to_lab(x)[250:350, 100:300].reshape(-1, 3).mean(0) for x in (photo, final))
    assert after[0] > 1.3 * before[0] and np.hypot(*after[1:]) > 1.3 * np.hypot(*before[1:])


def wood():
    photo = np.full((400, 400, 3), .45, np.float32)
    photo[200:] = [.045, .018, .012]
    draft = photo.copy()
    draft[200:] = [.10, .042, .026]
    return photo, draft, photo_grade.grade(photo, draft)[0]


@pytest.mark.parametrize('case', ['b2_06', 'b2_10'])
def test_burnt_or_black_patches_in_the_draft_do_not_reach_the_final(case, tmp_path):
    """g_first.py used to ask for a redraw here; now G's own pixels are not used, so the draft is good enough."""
    from g_first import align_g
    from ps_common import load_rgb, save_png
    from redraw_checks import clipping
    source = next((REAL / case).glob('original.*'))
    photo = load_rgb(source)
    draft = align_g(photo, load_rgb(REAL / case / 'g.png'))[0]
    h, w = draft.shape[:2]
    draft[int(.35 * h):int(.65 * h), int(.1 * w):int(.45 * w)] = 1
    draft[int(.35 * h):int(.65 * h), int(.55 * w):int(.9 * w)] = 0
    save_png(draft, tmp_path / 'g.png')
    (tmp_path / 'p.json').write_text('{}')
    run = run_tool('pipeline.py', source, tmp_path / 'g.png', tmp_path / 'p.json', tmp_path / 'o.png', tmp_path / 'r.json', '--g-direct', '--g-draw=2')
    assert run.returncode == 0, run.stderr[-500:]
    assert clipping(photo, load(tmp_path / 'o.png'))['reason'] is None


def dusk_scene(fade=1.):
    """A hazy dusk: grey-blue above, a little warm at the horizon, haze that darkens slowly into hills, a tower and water.
    fade: how much of that change of colour the photo has. The draft: the same place with a strong sunset."""
    height, width = 1100, 900
    y = np.linspace(0, 1, height)[:, None] * np.ones((1, width))
    down = np.clip(y / .5, 0, 1)
    haze = 1 - np.clip((y - .46) / .06, 0, 1)
    def scene(top, foot, light):
        lab = np.stack([light - 0 * y, top[0] + (foot[0] - top[0]) * down ** 2, top[1] + (foot[1] - top[1]) * down ** 2], -1)
        lab = lab * haze[..., None] + np.array([14., 0, -1]) * (1 - haze[..., None])
        lab[300:570, 420:480] = [20, 0, 0]
        return np.clip(to_srgb(lab_to_lin(lab)), 0, 1).astype(np.float32)
    photo = scene((-1, -3 - 9 * fade), (3 * fade, -3 + 10 * fade), 54)
    return photo, scene((3, -38), (28, 34), 42)


def test_a_dusk_sky_takes_the_sunset_without_a_line_in_the_haze():
    """2026-12-30, harbour at dusk: the final was grey where v1.6.9 had a sunset. The owner chose 75 % of G's change of colour."""
    photo, draft = dusk_scene()
    final, report = subject_light.relight(photo, photo, draft)
    assert report['blue_sky'] > .3
    was, wanted, got = (srgb_to_lab(x) for x in (photo, draft, final))
    for rows in (slice(30, 120), slice(380, 470)):                    # high up and over the horizon
        a, b, c = (x[rows, 100:300, 1:].reshape(-1, 2).mean(0) for x in (was, wanted, got))
        assert .55 < np.linalg.norm(c - a) / np.linalg.norm(b - a) < .9
    column = got[430:600, 100:300].mean(1)                            # through the haze into the hills: no step
    assert np.abs(np.diff(column[:, 1:], axis=0)).max() < 1.6
    assert np.abs(got[330:540, 430:470, 1:] - was[330:540, 430:470, 1:]).max() < 4          # the tower is not painted


def test_a_sunset_that_g_made_up_is_not_taken():
    photo, draft = dusk_scene(fade=0)                                 # an even grey sky
    assert subject_light.fading_sky(srgb_to_lab(photo).astype(np.float32)) is None
    assert subject_light.relight(photo, photo, draft)[1]['blue_sky'] == 0


@pytest.mark.parametrize('case', ['b1_04', 'b2_02', 'b2_08'])
def test_walls_and_screens_are_not_a_dusk_sky(case):
    assert subject_light.fading_sky(srgb_to_lab(load(next((REAL / case).glob('original.*')))).astype(np.float32)) is None


def test_one_material_is_lit_as_a_whole(tmp_path):
    """A bamboo blind that G drew more vivid in the middle came out orange with a grey stain at its right end."""
    _, photo, final = deliver('b1_04', tmp_path)
    h, w = photo.shape[:2]
    def chroma(picture, x):
        lab = srgb_to_lab(picture)[int(.20 * h):int(.24 * h), int(x * w):int((x + .03) * w), 1:].reshape(-1, 2).mean(0)
        return float(np.hypot(*lab))
    own, now = ([chroma(p, x) for x in (.60, .72, .82, .85)] for p in (photo, final))
    share = np.array(now) / np.array(own)
    assert share.min() > .8 * share.max(), share


def test_what_gets_lighter_does_not_wash_out():
    photo = np.full((400, 400, 3), .12, np.float32)
    photo[100:300, 100:300] = [.35, .14, .05]             # dark orange petals
    draft = np.clip(photo * 1.8, 0, 1)
    final, _ = photo_grade.grade(photo, draft)
    before, after = (np.median(srgb_to_lab(x)[150:250, 150:250].reshape(-1, 3), 0) for x in (photo, final))
    assert after[0] > before[0] and np.hypot(*after[1:]) >= .98 * np.hypot(*before[1:])
