"""2026-12-30: every bright photo is delivered as its own pixels with G's light on the subject (subject_light.py), dark ones and
exhibits on the look route through photo_grade.py. What the owner rejected must not come back."""
import json
from pathlib import Path

import numpy as np
import pytest

import look_route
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


def fin_scene():
    """A plane at sunset: a warm sky without any blue, vivid round the sun and dull at the sides, pale hills, a red fin with a
    white edge. In the draft everything is darker and richer, and the outline of the fin is 4 px off."""
    height, width = 1000, 1000
    y, x = np.mgrid[0:height, 0:width].astype(np.float32)
    sun = np.exp(-(((x - 700) / 330) ** 2 + ((y - 480) / 300) ** 2))[..., None]

    def scene(dull, vivid, hills, fin, edge, shift):
        lab = np.float32(dull) + sun * (np.float32(vivid) - np.float32(dull))
        lab[500:] = hills
        slope = 200 + (y - 300) * .15 + shift
        lab[(y > 300) & (x > slope) & (x < slope + 120)] = fin
        lab[(y > 300) & (x >= slope + 120) & (x < slope + 134)] = edge
        return np.clip(to_srgb(lab_to_lin(np.stack([blur(lab[..., c], 1) for c in range(3)], -1))), 0, 1).astype(np.float32)
    photo = scene((50, 8, 7), (52, 30, 20), (45, 0, -3), (20, 14, 5), (62, -2, -5), 0)
    draft = scene((44, 16, 10), (54, 40, 32), (33, 1, -11), (15, 34, 22), (72, 8, 10), 4)
    look = scene((44, 15, 9), (54, 38, 30), (33, 2, -9), (13, 19, 8), (50, 0, -4), 0)
    return photo, draft, look


def test_what_stands_beside_the_subject_is_not_lit_with_it():
    """2026-12-30, red tail fin at sunset: a pale rim on the hills all along the fin, and the fin's own edge went dull."""
    photo, draft, look = fin_scene()
    final = srgb_to_lab(subject_light.relight(photo, look, draft)[0])
    row = final[650:660].mean(0)
    left, right = 200 + 355 * .15, 200 + 355 * .15 + 134
    for beside in (slice(int(left) - 14, int(left) - 4), slice(int(right) + 5, int(right) + 15)):
        assert np.abs(row[beside, 0] - row[60:120, 0].mean()).max() < 1.5
    inside = np.hypot(*row[int(left) + 5:int(left) + 115, 1:].T)
    assert inside.min() > .85 * np.median(inside) and np.median(inside) > 25


def test_a_warm_sunset_is_one_sky():
    """The same photo: half of the sky counted as the subject and showed as a pink patch with a border."""
    photo, draft, look = fin_scene()
    final, report = subject_light.relight(photo, look, draft)
    assert report['one_sky'] > .3 and report['blue_sky'] == 0
    assert np.abs(srgb_to_lab(final)[20:280] - srgb_to_lab(look)[20:280]).max() < 2


def low_sun(sky, glow, sun, hills):
    """A plain warm sky, stronger towards a low sun, over hills."""
    y, x = np.mgrid[0:900, 0:760].astype(np.float32)
    away = np.hypot(x - 520, y - 470)
    lab = np.float32(sky) + np.exp(-(away / 150) ** 2)[..., None] * (np.float32(glow) - np.float32(sky))
    lab[y > 520 + .1 * np.abs(x - 520)] = hills
    lab[away < 40] = sun
    return np.stack([blur(lab[..., c], 1) for c in range(3)], -1).astype(np.float32)


def test_own_colour_leaves_one_sky_whole():
    """2026-12-30, the red tail fin again, another draft: the last step turned only the sky above the sun back to pink."""
    photo = low_sun((49, 17, 10), (54, 44, 24), (60, 63, 59), (45, 0, -3))
    final = low_sun((58, 30, 24), (63, 50, 50), (58, 69, 65), (38, 2, -8))
    assert np.abs(look_route.own_colour(photo, final, {'one_sky': 0.})[0] - final)[:400].max() > 5       # what it did
    held, area = look_route.own_colour(photo, final, {'one_sky': .4})
    assert np.abs(held - final)[:400].max() < .5 and area == 0


def test_own_colour_still_holds_things_under_one_sky():
    photo = low_sun((49, 17, 10), (54, 44, 24), (60, 63, 59), (45, 0, -3))
    final = low_sun((58, 30, 24), (63, 50, 50), (58, 69, 65), (38, 2, -8))
    photo[650:850, 100:400], final[650:850, 100:400] = (55, 5, 45), (55, 40, 25)      # a golden mat that came out pink
    held, area = look_route.own_colour(photo, final, {'one_sky': .4})
    assert area > .05 and held[750, 250, 1] < 20 and np.abs(held - final)[:400].max() < .5


def test_lettering_is_worked_out_on_the_same_picture():
    photo, draft, look = fin_scene()
    render, signs = subject_light.relighter(photo, look, draft), [(.2, .6, .4, .8)]
    render(())
    assert np.array_equal(render(signs)[0], subject_light.relight(photo, look, draft, None, signs)[0])
