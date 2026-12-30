"""v1.6.8: a G draft that is far too dark is not delivered as it is, and lifting the look no longer greys the photo.
The dark drafts here are real drafts pushed down the way the rejected garden draft of 2026-12-26 was (that photo is not
in the repository); they check the mechanics, not taste."""
import json
import subprocess
import sys

import numpy as np
from PIL import Image
import pytest

from conftest import ROOT, TOOLS
import g_first
import look_finish
import look_route
import pipeline
from look_transfer import cv2
from ps_common import blur, lab_to_lin, load_rgb, save_png, srgb_to_lab, to_srgb
from redraw_checks import too_dark
from test_v165 import real_g, run_pipeline

CASES = sorted(p.name for p in (ROOT / 'tests' / 'fixtures' / 'real_g').iterdir() if p.is_dir())
LIFTED = ['b1_05', 'b2_06', 'b2_08', 'b2_05']     # lake, display table, silk screen; b2_05 is a real dark draft
BORDER_LIMIT = 6


def darker(source, draft, target):
    """The draft with its light areas kept and everything else crushed to about a quarter of the original's median."""
    lab = srgb_to_lab(load_rgb(draft))
    L = lab[..., 0]
    k = min(1, .24 * np.median(srgb_to_lab(load_rgb(source))[..., 0]) / np.median(L))
    light = look_finish.ramp(L, 55, 95)
    colour = .55 + .45 * light
    crushed = np.stack([L * (k + (.82 - k) * light), lab[..., 1] * colour, lab[..., 2] * colour], -1)
    save_png(np.clip(to_srgb(np.clip(lab_to_lin(crushed), 0, 1)), 0, 1), target)
    return target


def amber(source, draft, target):
    """The same with dark amber light on everything sunlit, as in the drafts of the flower arrangement (2026-12-27)."""
    lab = srgb_to_lab(load_rgb(draft))
    L = lab[..., 0]
    k = min(1, .38 * np.median(srgb_to_lab(load_rgb(source))[..., 0]) / np.median(L))
    light = look_finish.ramp(L, 55, 95)
    lit = look_finish.ramp(blur(L, 2), 35, 70) * (1 - look_finish.ramp(-lab[..., 2], 2, 10))
    crushed = np.stack([L * (k + (.72 - k) * light), lab[..., 1] * .8 + 5 * lit, lab[..., 2] * .8 + 12 * lit], -1)
    save_png(np.clip(to_srgb(np.clip(lab_to_lin(crushed), 0, 1)), 0, 1), target)
    return target


def new_borders(photo, result):
    """How fast the change (result - photo) varies over 10 px where the photo itself is smooth: 99.5th percentile, Lab."""
    a, b, r = srgb_to_lab(photo), srgb_to_lab(result), 10
    window = np.ones((2 * r + 1, 2 * r + 1), np.uint8)
    span = lambda x: cv2.dilate(x, window) - cv2.erode(x, window)
    smooth = (span(np.float32(blur(a[..., 0], 2))) < 6) & (span(np.float32(blur(a[..., 2], 2))) < 5)
    smooth[:2 * r] = smooth[-2 * r:] = False
    smooth[:, :2 * r] = smooth[:, -2 * r:] = False
    assert smooth.sum() > 2000
    change = [blur(b[..., c] - a[..., c], 2) for c in range(3)]
    slope = np.sqrt(sum((np.roll(d, r, axis) - np.roll(d, -r, axis)) ** 2 for d in change for axis in (0, 1)))
    return float(np.percentile(slope[smooth], 99.5))


def rim(picture, distance):
    """Colour difference between the sky next to the leaves and the open sky a few pixels away."""
    lab = srgb_to_lab(picture)
    ring = lambda d: lab[np.abs(distance - d) < .3].mean(0)
    return float(np.linalg.norm(ring(1.4) - ring(6)))


def finish_case(case, folder, draft=None, boxes=()):
    source, real, _ = real_g(case)
    draft = draft or real
    looked = folder / 'look.png'
    night = ['--night'] if look_route.triggers(source, [])['very_dark'] else []
    subprocess.run([sys.executable, '-B', str(TOOLS / 'look_transfer.py'), str(source), str(draft), str(looked),
                    str(folder / 'look.json'), *night], check=True, capture_output=True)
    photo, look = load_rgb(source), load_rgb(looked)
    result, report = look_finish.finish(photo, load_rgb(draft), look, boxes)
    return photo, look, result, report


@pytest.fixture(scope='module', params=LIFTED)
def lifted(request, tmp_path_factory):
    folder = tmp_path_factory.mktemp(request.param)
    source, draft, _ = real_g(request.param)
    if request.param != 'b2_05':
        draft = darker(source, draft, folder / 'dark.png')
    return (request.param, *finish_case(request.param, folder, draft))


@pytest.mark.parametrize('before,after,expected', [
    (26.7, 5.9, True),     # the garden photo
    (11.8, 4.1, True),     # b2_05
    (27.1, 9.5, True),     # the garden photo, first draft on the phone
    (27.1, 10.7, True),    # second draft on the phone: just above near black, delivered as G direct by mistake
    (70, 20, True),        # a bright daylight photo pushed down: not near black, but far under half
    (50, 24, False),       # just under half and not near black
    (17.4, 10.1, False),   # b1_03, the darkest real draft that was fine
    (30, 18, False),       # 60 %: an ordinary moody draft
    (10, 4.5, False),      # a dark photo a little darker
])
def test_too_dark_rule(before, after, expected):
    lab = lambda L: np.dstack([np.full((40, 40), L, np.float32), np.zeros((40, 40, 2), np.float32)])
    report = too_dark(lab(before), lab(after))
    assert report['too_dark'] is expected
    assert report['ratio'] == pytest.approx(after / before, abs=.01)


def test_too_dark_looks_outside_the_keep_boxes():
    photo = np.zeros((40, 40, 3), np.float32)
    photo[..., 0] = 40
    draft = photo.copy()
    draft[:30, :, 0] = 5
    assert too_dark(photo, draft)['too_dark']
    assert not too_dark(photo, draft, [[0, 0, 40, 30]])['too_dark']
    assert not too_dark(photo, draft, [[0, 0, 40, 40]])['too_dark']


@pytest.mark.parametrize('case', CASES)
def test_real_drafts_are_not_called_too_dark(case):
    source, draft, params = real_g(case)
    photo = load_rgb(source)
    aligned, _ = g_first.align_g(photo, load_rgb(draft))
    boxes = g_first.pixel_boxes(g_first.regions_of(json.loads(params.read_text())), photo.shape)
    assert too_dark(srgb_to_lab(photo), srgb_to_lab(aligned), boxes)['too_dark'] is (case == 'b2_05')


def test_a_dark_draft_is_used_without_a_redraw_and_the_photo_stays_light(tmp_path):
    source, draft, _ = real_g('b2_10')
    params, out, receipt = tmp_path / 'p.json', tmp_path / 'o.png', tmp_path / 'r.json'
    params.write_text('{}')
    normal = run_pipeline(source, draft, params, out, receipt, '--g-direct', '--g-draw=1')
    assert normal['verdict'] == 'DELIVER_LOOK (main route)' and not normal['steps']['look']['dark_floor']['lifted']
    dark = darker(source, draft, tmp_path / 'dark.png')
    result = run_pipeline(source, dark, params, out, receipt, '--g-direct', '--g-draw=1')
    assert result['verdict'] == 'DELIVER_LOOK (main route)'
    assert result['summary']['label'] == '原片像素 + G 光色' and result['next'] == []
    assert result['steps']['look']['g_used'] == 'dark.png'
    light = [np.median(srgb_to_lab(load_rgb(x))[..., 0]) for x in (source, out)]
    assert light[1] >= .54 * light[0]
    assert result['steps']['look']['dark_floor']['lifted'] and out.exists()


def test_failed_look_after_a_dark_draft_delivers_quick_n(tmp_path, monkeypatch):
    source, draft, _ = real_g('b1_04')
    params, out, receipt = tmp_path / 'p.json', tmp_path / 'o.png', tmp_path / 'r.json'
    params.write_text('{}')
    monkeypatch.setattr(g_first, 'run', lambda *a, **k: {
        'verdict': 'TOO_DARK', 'next': [], 'output': None, 'steps': {'g_first': {'mode': 'g-direct'}}})
    monkeypatch.setattr(look_route, 'run', lambda *a, **k: {'verdict': 'FAILED: x'})
    monkeypatch.setattr(sys, 'argv', ['pipeline.py', *map(str, (source, draft, params, out, receipt)), '--g-direct', '--g-draw=1'])
    assert pipeline.main() == 0
    assert json.loads(receipt.read_text())['verdict'] == 'DELIVER_QUICK_N (G draft too dark)' and out.exists()


def test_lifted_photo_is_not_too_dark_not_grey_and_not_more_vivid(lifted):
    case, photo, look, result, report = lifted
    before, after = srgb_to_lab(photo), srgb_to_lab(result)
    assert report['lifted'] and report['registered']
    assert np.median(after[..., 0]) >= .54 * np.median(before[..., 0])
    colour = lambda x: blur(np.float32(look_finish.saturation(look_finish.to_linear(x))), 2)
    s0, s_look, s1 = colour(photo), colour(look), colour(result)
    # greyer than both the photo and the look: what lifting L* alone did (10th percentile .69 on b1_05, .71 on b2_06)
    paler = np.minimum(s0, s_look)
    coloured = (before[..., 0] > 25) & (paler > .2)
    assert np.percentile(s1[coloured] / paler[coloured], 10) > .95, case
    found = look_finish.find_sky(before, np.zeros(photo.shape[:2], np.float32))
    vivid = (blur(s0, 4) > .5) & (before[..., 0] > 30) & (found is None or blur(found['sky'], 4) < .02)     # not the sky nor its edge
    if vivid.sum() > 2000:
        assert s1[vivid].mean() < 1.1 * s0[vivid].mean(), case


def test_lifted_photo_gets_no_new_borders(lifted):
    case, photo, _, result, _ = lifted
    assert new_borders(photo, result) < BORDER_LIMIT, case


def picture(lab):
    return np.float32(np.clip(to_srgb(np.clip(lab_to_lin(np.float32(lab)), 0, 1)), 0, 1))


def hue(lab):
    return float(np.degrees(np.arctan2(lab[..., 2].mean(), lab[..., 1].mean())))


@pytest.mark.parametrize('needs_floor', [True, False])
def test_dark_wood_keeps_its_hue(monkeypatch, needs_floor):
    """The garden ceiling and doors: look_transfer's extrapolation gave them hues neither the photo nor G has."""
    monkeypatch.setattr(look_finish, 'register', lambda *a: (np.eye(3), 200))
    photo, look = np.zeros((300, 400, 3)), np.zeros((300, 400, 3))
    photo[:], look[:] = (45, 4, 10), (12 if needs_floor else 40, 4, 10)
    photo[60:160, 80:300], look[60:160, 80:300] = (9, 8, 5), (6, 2, 9)        # 32 degrees became 77
    draft = photo.copy()
    draft[..., 0] = look[..., 0]
    result, report = look_finish.finish(picture(photo), picture(draft), picture(look))
    wood = srgb_to_lab(result)[90:130, 120:260]
    assert report['lifted'] is needs_floor
    assert abs(hue(wood) - 32) < 6 and np.hypot(wood[..., 1].mean(), wood[..., 2].mean()) > 3


def test_a_pale_lit_wall_stays_warm_but_does_not_turn_pink(monkeypatch):
    """2026-12-27, third phone run: G drew the sunlit grey wall dark amber; lifted back to the photo's brightness that is
    pink (hue 83 became 68). The light stays G's: as bright and as strong in colour as before, only the hue is held."""
    monkeypatch.setattr(look_finish, 'register', lambda *a: (np.eye(3), 200))
    photo, look = np.zeros((400, 600, 3)), np.zeros((400, 600, 3))
    photo[:], look[:] = (35, 2, 6), (10, 1, 3)
    wall = np.s_[60:200, 80:520]
    photo[wall], look[wall] = (73, 2, 15), (50, 8, 20)
    results = []
    for held in (True, False):
        if not held:
            monkeypatch.setattr(look_finish, 'PALE_TURN', 180.)
        result, report = look_finish.finish(picture(photo), picture(look), picture(look))
        assert report['lifted']
        results.append(srgb_to_lab(result))
    inner = np.s_[90:170, 120:480]
    with_rule, without = (r[inner].reshape(-1, 3).mean(0) for r in results)
    strength = lambda lab: np.hypot(lab[1], lab[2])
    assert hue(photo[wall]) - hue(results[1][inner]) > 12 and hue(photo[wall]) - hue(results[0][inner]) < look_finish.PALE_TURN + 1.5
    assert abs(with_rule[0] - without[0]) < 1 and abs(strength(with_rule) - strength(without)) < 1.5
    assert strength(with_rule) > strength((73, 2, 15)) + 4                  # still warmer than in the photo


def test_lamp_reflections_are_not_taken_for_a_wall(monkeypatch, tmp_path):
    """b2_05, blue vase: the first version of the rule for pale walls gave the small lamp reflections a red and green edge."""
    _, _, with_rule, report = finish_case('b2_05', tmp_path)
    monkeypatch.setattr(look_finish, 'PALE_TURN', 180.)
    _, _, without, _ = finish_case('b2_05', tmp_path)
    assert report['lifted'] and np.abs(with_rule - without).max() < 8 / 255


def test_no_pale_rim_between_leaves_and_sky(monkeypatch):
    """Phones sharpen a pale line along leaves; when the sky gets deeper the line has to follow it."""
    monkeypatch.setattr(look_finish, 'register', lambda *a: (np.eye(3), 200))
    photo, look = np.zeros((400, 600, 3)), np.zeros((400, 600, 3))
    photo[:], look[:] = (35, -8, 12), (8, -4, 6)
    photo[:200], look[:200] = (80, -5, -20), (42, -4, -34)
    photo[80:84, 100:500], look[80:84, 100:500] = (87, -3, -9), (74, -2, -8)       # the line, then the leaf under it
    photo[84:110, 100:500], look[84:110, 100:500] = (18, -5, 6), (5, -2, 3)
    result, report = look_finish.finish(picture(photo), picture(look), picture(look))
    assert report['lifted'] and report['sky']
    line = lambda x: srgb_to_lab(x)[81:83, 150:450].reshape(-1, 3).mean(0) - srgb_to_lab(x)[60:66, 150:450].reshape(-1, 3).mean(0)
    assert np.linalg.norm(line(result)) <= np.linalg.norm(line(picture(photo))) + .5
    assert np.linalg.norm(line(picture(look))) > 30


@pytest.mark.parametrize('boxed', [True, False])
def test_turquoise_sign_does_not_tint_the_sky_and_keeps_its_colour(monkeypatch, boxed):
    """2026-12-26 phone run: the couplets in the keep boxes fed the sky's gradient (16 % of its samples). The sky low in
    the frame and the gaps in the trees turned violet, a shaded white wall turned orange."""
    monkeypatch.setattr(look_finish, 'register', lambda *a: (np.eye(3), 200))
    sign, box = np.s_[230:470, 500:600], (500 / 640, 230 / 480, 600 / 640, 470 / 480)
    sky, results = np.s_[20:90, 40:600], []
    for with_sign in (False, True):
        photo, look = np.zeros((480, 640, 3)), np.zeros((480, 640, 3))
        photo[:], look[:] = (35, -8, 12), (8, -4, 6)
        photo[:100], look[:100] = (82, -6, -12), (60, -5, -13)
        if with_sign:
            photo[sign], look[sign] = (69, -24, -24), (42, -9, -9)             # G drew the sign darker and paler
        photo, look = picture(photo), picture(look)
        result, report = look_finish.finish(photo, look, look, [box] if boxed else [])
        assert report['lifted'] and report['sky']
        results.append(srgb_to_lab(result))
    text = np.zeros((480, 640), np.float32)
    text[sign] = boxed
    samples = look_finish.find_sky(srgb_to_lab(photo), text)['blue'] > .8          # what the sky's gradient is fitted to
    assert samples[sky].mean() > .95 and samples[sign].mean() < .01
    plain, signed = results
    assert np.abs(plain[sky] - signed[sky]).max() < 1
    if boxed:
        L, a, b = signed[sign][20:-20, 20:-20].reshape(-1, 3).mean(0)
        assert .88 * 69 < L < .95 * 69 and np.hypot(a, b) > .8 * np.hypot(24, 24)


def test_gaps_between_leaves_share_one_sky_colour(monkeypatch):
    """JPEG stores colour in blocks: gaps of one sky read as blue here and white there. They must not split into
    violet and white tiles (the small tree in the garden photo)."""
    monkeypatch.setattr(look_finish, 'register', lambda *a: (np.eye(3), 200))
    photo, look = np.zeros((480, 640, 3)), np.zeros((480, 640, 3))
    photo[:], look[:] = (35, -8, 12), (8, -4, 6)
    photo[:240], look[:240] = (84, -4, -16), (45, -3, -34)
    leaf = np.random.default_rng(5).random((40, 50)).repeat(4, 0).repeat(4, 1) < .4
    y, x = np.mgrid[0:160, 0:200] // 16
    tile = np.where((x + y) % 2, -9., 0.)                                          # blueness by 16 px block
    for lab, bright in ((photo, 86), (look, 80)):
        area = lab[60:220, 200:400]
        area[..., 0], area[..., 1] = np.where(leaf, 25 if lab is photo else 6, bright), np.where(leaf, -6, 1)
        area[..., 2] = np.where(leaf, 8, tile)
    result, report = look_finish.finish(picture(photo), picture(look), picture(look))
    assert report['sky']
    lab = srgb_to_lab(result)[60:220, 200:400]
    inner = np.zeros_like(leaf)
    inner[32:-32, 32:-32] = True
    blue, white = (lab[inner & ~leaf & ((x + y) % 2 == k)].mean(0) for k in (1, 0))
    assert np.linalg.norm(blue - white) < 15                 # 9 in the photo; 27 when every pixel was judged alone


def test_box_around_a_sign_in_the_dark_does_not_show(monkeypatch):
    """2026-12-26, first new photo: the eaves behind the sign were held at the photo's brightness inside the box only,
    and the box appeared as a pale rectangle (17 against 8 of 255)."""
    monkeypatch.setattr(look_finish, 'register', lambda *a: (np.eye(3), 200))
    photo, look = np.zeros((480, 640, 3)), np.zeros((480, 640, 3))
    photo[:], look[:] = (45, 2, 8), (14, 1, 4)
    photo[250:], look[250:] = (5, 1, -3), (1.5, 0, -1)                       # near-black eaves
    sign = np.s_[320:380, 260:400]
    photo[sign], look[sign] = (33, -3, 1), (20, 0, 5)
    photo, look = picture(photo), picture(look)
    result, report = look_finish.finish(photo, look, look, [(200 / 640, 280 / 480, 460 / 640, 420 / 480)])
    assert report['lifted']
    L0, L1 = srgb_to_lab(photo)[..., 0], srgb_to_lab(result)[..., 0]
    assert L1[sign][15:-15, 15:-15].mean() > L0[sign][15:-15, 15:-15].mean() - .7
    assert abs(L1[330:370, 215:245].mean() - L1[330:370, 100:180].mean()) < .5          # inside against outside the box


def sky_scene(sky, drawn, wall=None):
    """Sky over dark trees; optionally a shaded, slightly blue white wall at the bottom. Lab in the photo and in the look."""
    photo, look = np.zeros((900, 640, 3)), np.zeros((900, 640, 3))
    photo[:], look[:] = (35, -8, 12), (8, -4, 6)
    photo[:220], look[:220] = sky, drawn
    if wall:
        photo[780:], look[780:] = wall, (30, wall[1], wall[2])
    return picture(photo), picture(look)


@pytest.mark.parametrize('drawn', [(66, -4, -19), (67, -3, -10), (52, -4, -30)])
def test_clear_sky_gets_bluer_when_it_gets_darker(monkeypatch, drawn):
    """2026-12-26: from three drafts of the garden photo the sky came out at saturation 143, 88 and 81 - as blue or as grey
    as G happened to draw it. The photo has 70; darker and that grey it looked like an overcast day."""
    monkeypatch.setattr(look_finish, 'register', lambda *a: (np.eye(3), 200))
    photo, look = sky_scene((86, -7, -18), drawn)
    result, report = look_finish.finish(photo, look, look)
    assert report['lifted'] and report['sky']
    part = np.s_[40:180, 60:580]
    s = look_finish.saturation(look_finish.to_linear(result))[part] * 255
    assert 108 < s.mean() < 150 and s.max() - s.min() < 12
    assert srgb_to_lab(result)[part][..., 0].mean() < srgb_to_lab(photo)[part][..., 0].mean() - 5


def test_nearly_white_sky_is_not_made_blue_and_a_shaded_wall_is_not_sky(monkeypatch):
    monkeypatch.setattr(look_finish, 'register', lambda *a: (np.eye(3), 200))
    colour = lambda x, part: look_finish.saturation(look_finish.to_linear(x))[part].mean()
    part = np.s_[40:180, 60:580]
    photo, look = sky_scene((90, -1, -5), (66, -1, -4))
    assert colour(look_finish.finish(photo, look, look)[0], part) < colour(photo, part) + .06
    photo, look = sky_scene((86, -7, -18), (66, -4, -19), wall=(69, -2, -7.5))
    wall = np.s_[810:880, 60:580]
    weight = look_finish.find_sky(srgb_to_lab(photo), np.zeros(photo.shape[:2], np.float32))['sky']
    assert weight[part].mean() > .95 and weight[wall].max() < .02


def test_blue_sign_is_not_sky_and_dim_lettering_is_not_darker(tmp_path):
    source, draft, _ = real_g('b1_05')
    dark = darker(source, draft, tmp_path / 'dark.png')
    sign, dim = (.15, .28, .35, .38), (.60, .68, .75, .80)         # a patch of sky; dark twigs above the water
    photo, _, result, report = finish_case('b1_05', tmp_path, dark, [sign, dim])
    h, w = photo.shape[:2]
    inside = lambda box, m=20: np.s_[int(box[1] * h) + m:int(box[3] * h) - m, int(box[0] * w) + m:int(box[2] * w) - m]
    text = np.zeros((h, w), np.float32)
    text[inside(sign, 0)] = 1
    lab0, lab1 = srgb_to_lab(photo), srgb_to_lab(result)
    free, boxed = (look_finish.find_sky(lab0, t)['sky'][inside(sign)].mean() for t in (np.zeros((h, w), np.float32), text))
    assert report['sky'] and free > .5 and boxed < .01
    L0, L1 = lab0[..., 0][inside(dim)], lab1[..., 0][inside(dim)]
    low = blur(lab0[..., 0], 8)[inside(dim)] < 44
    assert low.sum() > 2000 and np.median((L1 - L0)[low]) > -1


@pytest.mark.parametrize('case', ['b1_05', 'b2_08'])
def test_photo_that_needs_no_floor_only_loses_stray_dark_colours(tmp_path, case):
    photo, look, result, report = finish_case(case, tmp_path)
    assert not report['lifted'] and report['blend'] == 0 and report['dark_colour_fixed'] > .01
    lit = blur(srgb_to_lab(photo)[..., 0], 1.5) >= look_finish.DARK[1]
    assert np.array_equal(look[lit], result[lit])
    assert np.abs(result - look).mean() * 255 < 1
    assert np.abs(srgb_to_lab(result)[..., 0] - srgb_to_lab(look)[..., 0]).max() < 2.5


@pytest.mark.parametrize('level', [.5, .1])
def test_draft_that_cannot_be_registered_does_not_stop_the_finish(monkeypatch, level):
    monkeypatch.setattr(look_finish, 'register', lambda *a: (None, 0))
    rng = np.random.default_rng(3)
    photo = np.float32(np.clip(.5 + blur(np.float32(rng.normal(0, 2, (240, 320))), 6)[..., None] * [1, .8, .5], 0, 1))
    look = photo * level * 2
    result, report = look_finish.finish(photo, photo, look)
    assert report['registered'] is False and np.isfinite(result).all()
    assert np.array_equal(result, look) if level == .5 else report['lifted'] and result.mean() > 1.5 * look.mean()


def warm_scene(object0, object1):
    """A warm object in the sun on a grey wall: its Lab in the photo and in the look."""
    photo, look = np.zeros((480, 640, 3)), np.zeros((480, 640, 3))
    photo[:], look[:] = (40, 0, 3), (14, 1, 3)
    photo[180:320, 160:480], look[180:320, 160:480] = object0, object1
    return picture(photo), picture(look)


@pytest.mark.parametrize('object0,object1,expected', [
    ((79, 5, 55), (51, 13, 32), (80, 82)),       # a golden mat G drew amber: 85 degrees may turn by 4, not by 17
    ((81, 7.5, 56), (48, 19, 38.5), (77.5, 80)),  # the same mat in the phone's draft, brighter than white can be once lifted
    ((60, 3, 17), (45, 9, 26), (68, 74)),        # sunlit stone has little colour of its own: it takes G's warm light
    ((66, 0, 42), (52, 3, 43), (85, 88)),        # sunlit leaves G turned by 4 degrees: as G drew them
])
def test_sunlit_object_with_a_colour_of_its_own_keeps_its_hue(monkeypatch, object0, object1, expected):
    """2026-12-26, flower arrangement: "sunlit warm things take G's light" also took the mat; lifted back to the photo's
    brightness, G's dark amber came out pink."""
    monkeypatch.setattr(look_finish, 'register', lambda *a: (np.eye(3), 200))
    photo, look = warm_scene(object0, object1)
    result, report = look_finish.finish(photo, look, look)
    assert report['lifted']
    assert expected[0] < hue(srgb_to_lab(result)[220:280, 220:420]) < expected[1]


def test_gold_next_to_blue_gets_no_green_edge(monkeypatch, tmp_path):
    """b2_05, gold rim on blue glaze: judged together with the blue beside it, the gold was turned past its own hue and
    got a green edge. Keeping a hue may only bring it nearer to the photo's."""
    photo, _, kept, report = finish_case('b2_05', tmp_path)
    monkeypatch.setattr(look_finish, 'TURN', 180.)
    _, _, free, _ = finish_case('b2_05', tmp_path)
    angle = lambda x: (lambda lab: np.arctan2(lab[..., 2], lab[..., 1]))(srgb_to_lab(x))
    away = lambda x: np.abs(np.degrees(np.angle(np.exp(1j * (angle(x) - angle(photo))))))
    changed = np.abs(kept - free).max(-1) > 8 / 255
    assert report['lifted'] and changed.sum() > 300
    assert (away(kept) > away(free) + 3)[changed].mean() < .01


# 2026-12-28: 31 photos with four kinds of drafts were searched for colours, spots and edges that neither the photo nor the
# draft has. Everything found came from this step taking something else for the sky, or treating the sky unevenly.
def photo_of(name):
    folder = ROOT / 'tests' / 'fixtures'
    if (folder / 'real_g' / name).is_dir():
        return real_g(name)[:2]
    source = next((folder / 'real').glob(name + '.*'))
    return source, source


def sky_of(name):
    lab = srgb_to_lab(load_rgb(photo_of(name)[0]))
    return lab, look_finish.find_sky(lab, np.zeros(lab.shape[:2], np.float32))


def even_colour(x, r=1.5):
    lab = srgb_to_lab(x)
    return np.stack([blur(lab[..., c], r) for c in range(3)], -1)


def largest(mask):
    """pixels of the largest connected spot"""
    mask = cv2.dilate(cv2.erode(np.uint8(mask), np.ones((3, 3), np.uint8)), np.ones((3, 3), np.uint8))
    count, _, stats, _ = cv2.connectedComponentsWithStats(mask)
    return int(stats[1:, 4].max()) if count > 1 else 0


@pytest.fixture(scope='module', params=['b1_05-dark', 'b1_03-dark', 'b2_05-real', 'b2_07-amber', 'b2_10-dark', 'b2_10-amber',
                                        '01_building-dark', '04_willow_lake-amber'])
def searched(request, tmp_path_factory):
    name, kind = request.param.split('-')
    folder = tmp_path_factory.mktemp(name)
    source, draft = photo_of(name)
    if kind != 'real':
        draft = {'dark': darker, 'amber': amber}[kind](source, draft, folder / 'draft.png')
    looked = folder / 'look.png'
    night = ['--night'] if look_route.triggers(source, [])['very_dark'] else []
    subprocess.run([sys.executable, '-B', str(TOOLS / 'look_transfer.py'), str(source), str(draft), str(looked),
                    str(folder / 'look.json'), *night], check=True, capture_output=True)
    photo, given = load_rgb(source), load_rgb(draft)
    result, report = look_finish.finish(photo, given, load_rgb(looked))
    assert report['lifted'] and report['registered']
    h, w = photo.shape[:2]
    return request.param, photo, cv2.resize(np.float32(given), (w, h), interpolation=cv2.INTER_LINEAR), result


def test_no_colour_that_neither_the_photo_nor_the_draft_has(searched):
    """Tiles beside the sky came out green, and so did the gold foot of a vase."""
    case, photo, draft, result = searched
    p, d, r = (even_colour(x) for x in (photo, draft, result))
    at = lambda x: x[..., 1:] * ((r[..., :1] + 16) / (x[..., :1] + 16))                # the same colour at the final's brightness
    a, b, c = at(p), at(d), r[..., 1:]
    k = np.clip(((c - a) * (b - a)).sum(-1) / np.maximum(((b - a) ** 2).sum(-1), 1e-6), 0, 1)[..., None]
    away = np.linalg.norm(a + k * (b - a) - c, axis=-1)                               # from everything between the two
    found = look_finish.find_sky(srgb_to_lab(photo), np.zeros(photo.shape[:2], np.float32))
    ground = 1 if found is None else blur(found['sky'], 2) < .02                      # the sky is deepened on purpose
    assert largest((away > 16) & (r[..., 0] > 25) & ground) < 180, case                # 0-142 now; the tiles had 464 and 1001


def test_no_spot_or_edge_on_an_even_surface(searched):
    """A yellow spot with a hard edge on a pale stand; a dark cloud in a plain sky; an arc across a lake."""
    case, photo, _, result = searched
    before, change = even_colour(photo, 2), even_colour(result, 2) - even_colour(photo, 2)
    window = np.ones((19, 19), np.uint8)
    span = lambda x: np.max([cv2.dilate(x[..., c], window) - cv2.erode(x[..., c], window) for c in range(3)], 0)
    assert largest(span(change) - span(before) > 7) < 1500, case                 # the yellow spot was 5400


def test_window_panes_a_display_stand_and_a_strip_between_towers_are_not_sky():
    for name in ('b1_03', 'b2_05', '01_building'):
        assert sky_of(name)[1] is None, name


def test_water_below_the_horizon_is_not_sky():
    lab, found = sky_of('b1_05')
    h = lab.shape[0]
    assert found['sky'][int(.35 * h):int(.45 * h)][lab[int(.35 * h):int(.45 * h), :, 0] > 70].mean() > .9
    assert found['sky'][int(.75 * h):].max() < .02 and found['blue'][int(.75 * h):].max() < .02


def test_sunlit_tiles_keep_no_pale_line_against_the_sky(tmp_path):
    source, draft, _ = real_g('b2_10')
    photo, _, result, report = finish_case('b2_10', tmp_path, darker(source, draft, tmp_path / 'dark.png'))
    assert report['sky']
    before, after = srgb_to_lab(photo), srgb_to_lab(result)

    def line(lab):
        values = []
        for x in range(600, 1140, 4):
            tiles = np.nonzero(before[330:560, x, 2] > 8)[0]
            if len(tiles):
                y, L = 330 + tiles[0], lab[:, x, 0]
                values.append(L[y - 3:y + 4].max() - max(np.median(L[y - 14:y - 6]), np.median(L[y + 5:y + 12])))
        return np.percentile(values, 90)
    assert line(after) <= line(before) + .5


def test_a_sky_that_fades_into_a_white_horizon_gets_no_clouds(monkeypatch):
    """Colour is stored in blocks (JPEG): the fading sky was cut into deep and pale pieces along them."""
    monkeypatch.setattr(look_finish, 'register', lambda *a: (np.eye(3), 200))
    h, w = 900, 600
    photo, look = np.zeros((h, w, 3)), np.zeros((h, w, 3))
    photo[:], look[:] = (35, -8, 12), (8, -4, 6)
    down = np.linspace(0, 1, 500)[:, None]
    noise = np.random.default_rng(3).normal(0, 1.2, (500 // 16 + 1, w // 16 + 1)).repeat(16, 0).repeat(16, 1)[:500, :w]
    for lab, top, end in ((photo, (76, -4, -24), (90, -1, -2)), (look, (40, -3, -26), (60, -1, -4))):
        for c in range(3):
            lab[:500, :, c] = top[c] + (end[c] - top[c]) * down
    photo[:500, :, 2] += noise
    result, report = look_finish.finish(picture(photo), picture(look), picture(look))
    assert report['lifted'] and report['sky']
    L = np.stack([blur(srgb_to_lab(x)[..., 0], 3) for x in (result, picture(photo))])[:, 20:480, 20:-20]
    assert np.abs(L[0] - L[0].mean(1, keepdims=True)).max() < 1.5                  # no clouds
    assert np.diff(L[0].mean(1)[::20]).max() < 5 and np.diff(L[0].mean(1)[::20]).min() > -1        # no edge of a cloud


def test_the_sky_does_not_glow(monkeypatch):
    monkeypatch.setattr(look_finish, 'register', lambda *a: (np.eye(3), 200))
    part = np.s_[40:180, 60:580]
    photo, look = sky_scene((78, -4, -24), (30, 6, -48))
    vivid = lambda x: look_finish.saturation(look_finish.to_linear(x))[part].mean()
    assert vivid(look) > .85 and vivid(look_finish.finish(photo, look, look)[0]) < look_finish.SKY_LIMIT + .04


def test_an_orange_panel_stays_orange(tmp_path):
    """The last rule: behind the bronze ox the lifted panel came out pinkish grey, which neither the photo nor the draft is."""
    source, draft, _ = real_g('b2_07')
    dark = darker(source, draft, tmp_path / 'dark.png')
    photo, _, result, report = finish_case('b2_07', tmp_path, dark)
    panel = np.s_[340:395, 412:445]
    colours = [srgb_to_lab(x)[panel].reshape(-1, 3).mean(0) for x in (photo, result)]
    angle, strength = zip(*[(np.degrees(np.arctan2(c[2], c[1])), np.hypot(c[1], c[2]) / c[0]) for c in colours])
    assert report['foreign_colour_fixed'] > 0
    assert abs(angle[1] - angle[0]) < 10 and strength[1] > .75 * strength[0]


def test_what_g_drew_differently_does_not_colour_the_photo(monkeypatch):
    """The last rule may not carry the colour of G's own leaves to the photo's flowers."""
    monkeypatch.setattr(look_finish, 'register', lambda *a: (np.eye(3), 200))
    noise = [np.random.default_rng(seed).normal(0, 9, (400, 600)) for seed in (1, 2)]
    photo, draft = np.zeros((400, 600, 3)), np.zeros((400, 600, 3))
    photo[:], draft[:] = (45, 30, 45), (12, -14, 10)
    photo[..., 0] += noise[0]
    draft[..., 0] += np.abs(noise[1])
    look = photo.copy()
    look *= .4
    result, report = look_finish.finish(picture(photo), picture(draft), picture(look))
    part = np.s_[60:340, 60:540]
    assert report['lifted'] and abs(hue(srgb_to_lab(result)[part]) - hue(photo[part])) < 6


def open_sky_scene(top, bottom, add=None):
    """400 rows of sky from one colour to another over dark trees, and the dark look a far too dark draft gives it."""
    h, w = 900, 640
    photo = np.zeros((h, w, 3))
    photo[:] = (35, -8, 12)
    photo[:400] = np.float64(top) + (np.float64(bottom) - top) * np.linspace(0, 1, 400)[:, None, None]
    if add:
        add(photo)
    look = photo * (.42, .75, .75)
    return picture(photo), picture(look)


@pytest.mark.parametrize('bottom', [(88, 10, 32), (92, 0, 4)], ids=['sunset', 'haze'])
def test_a_sky_from_blue_to_warm_or_white_has_no_edge(monkeypatch, bottom):
    """The blue half was deepened, the other not: a hard line across the sky. A sunset keeps its glow."""
    monkeypatch.setattr(look_finish, 'register', lambda *a: (np.eye(3), 200))
    photo, look = open_sky_scene((68, -3, -26), bottom)
    result, report = look_finish.finish(photo, look, look)
    assert report['lifted'] and report['sky']
    before, after = (srgb_to_lab(x)[10:380, 40:-40].mean(1) for x in (photo, result))
    change = after - before
    assert np.abs(change[24:] - change[:-24]).max() < 6                    # 17 and more with the edge
    assert change[:60, 0].max() < -8                                       # deep above
    if bottom[2] > 20:
        assert after[-20:, 0].mean() > .85 * before[-20:, 0].mean()


def test_a_white_building_keeps_its_edges_against_the_sky(monkeypatch):
    """Its outer 20 px were painted over with sky."""
    monkeypatch.setattr(look_finish, 'register', lambda *a: (np.eye(3), 200))

    def building(photo):
        photo[140:420, 220:420] = (93, 1, 6)
    photo, look = open_sky_scene((74, -4, -24), (84, -5, -16), building)
    lab = srgb_to_lab(look_finish.finish(photo, look, look)[0])
    inside = lab[220:320, 290:350].reshape(-1, 3).mean(0)
    for edge in (lab[220:320, 223:230], lab[220:320, 410:417], lab[143:150, 290:350]):
        assert np.linalg.norm(edge.reshape(-1, 3).mean(0) - inside) < 5


def test_thin_clouds_stay_white(monkeypatch):
    """They were tinted like the deepened sky: 0.67 of the difference in colour was left; now 0.78."""
    monkeypatch.setattr(look_finish, 'register', lambda *a: (np.eye(3), 200))
    y, x = np.mgrid[0:900, 0:640]
    veil = (.6 * np.exp(-((y - 160) ** 2 / 2 / 18 ** 2 + (x - 320) ** 2 / 2 / 60 ** 2)))[..., None]

    def cloud(photo):
        photo += veil * ((94, 0, 0) - photo)
    photo, look = open_sky_scene((70, -4, -28), (74, -4, -24), cloud)
    before, after = (srgb_to_lab(x) for x in (photo, look_finish.finish(photo, look, look)[0]))
    differs = lambda lab: np.linalg.norm((lab[150:170, 300:340].mean((0, 1)) - lab[150:170, 20:40].mean((0, 1))))
    assert differs(after) > .72 * differs(before)
    assert after[150:170, 300:340, 1].mean() > -6                          # not turquoise
