"""v1.6.8: what is joined from two pictures must be hard to see, whatever the photo, the box and the route.
2026-12-27, flower arrangement on the phone: the bright squares of the day before were gone, but the main route, which nobody
measured, left a yellow patch on the mat beside the fruit and squares of coarser wall around the twigs. The owner: do not mend
one spot after another, prevent the kind. 15 of the 17 real photos here had no keep box at all, so no test could have seen it.
Hence: boxes are put on real photos automatically, every route runs through the pipeline as an agent runs it, and the finals
are measured by a check that does not know how they were made. That photo is not in the repository; it is redrawn below."""
import json

import numpy as np
import pytest

from conftest import run_tool
import keep_regions
import look_route
import seamless
from ps_common import blur, load_rgb, save_png, srgb_to_lab
from seamless import LIMIT, TURN, follow, hold, trace
from test_v165 import real_g
from test_v168_look_finish import darker, picture

H, W = 720, 960
TWIG, FRUIT, LABEL = [.18, .10, .42, .50], [.52, .70, .68, .90], [.05, .66, .17, .88]


def flowers():
    """Photo and G draft, L*a*b*: a rough grey wall with a twig, a golden mat on a dark table with fruit and a label. In
    the draft the wall is smooth and warm, the mat brown and dark, twig and fruit redrawn, the lettering wrong."""
    rng = np.random.default_rng(7)
    grain = rng.normal(0, 1, (H, W)).astype(np.float32)
    grain = blur(grain, 1.6)
    grain *= 1.3 / grain.std()
    y, x = np.mgrid[:H, :W].astype(np.float32)
    photo, draft = np.zeros((H, W, 3), np.float32), np.zeros((H, W, 3), np.float32)
    glow = 20 * np.exp(-((x - .4 * W) ** 2 + (y - .55 * H) ** 2) / (2 * (.28 * W) ** 2))
    photo[...] = np.stack([58 + 4 * x / W + grain, np.full_like(x, 1), np.full_like(x, 7)], -1)
    draft[...] = np.stack([36 + glow + .15 * grain, np.full_like(x, 7), np.full_like(x, 20)], -1)
    table = y > .62 * H
    photo[table], draft[table] = (14, 8, 6), (9, 8, 7)
    mat = (y > .72 * H) & (y < .92 * H) & (x > .2 * W) & (x < .85 * W)
    weave = 3 * np.sign(np.sin(x / 2.6))
    photo[mat] = np.stack([84 + weave, np.full_like(x, 4), np.full_like(x, 55)], -1)[mat]
    draft[mat] = np.stack([50 + weave, np.full_like(x, 18), np.full_like(x, 38)], -1)[mat]
    for lab, off, colour in ((photo, 0, (34, 4, 12)), (draft, 1, (45, 14, 32))):
        stem = (np.abs(x - .30 * W - off - .12 * (y - .3 * H)) < 4) & (y > .16 * H) & (y < .44 * H)
        side = (np.abs(y - .26 * H - off) < 3) & (x > .30 * W) & (x < .38 * W)
        lab[stem | side] = colour
    for lab, colour, spots in ((photo, (46, 34, 30), 9), (draft, (50, 42, 48), 2)):
        ball = ((x - .60 * W) ** 2 + (y - .81 * H) ** 2) < (.045 * W) ** 2
        lab[ball] = np.stack([colour[0] + spots * np.sin(x / 3) * np.sin(y / 4), np.full_like(x, colour[1]), np.full_like(x, colour[2])], -1)[ball]
    for lab, paper, shift in ((photo, (78, 2, 12), 0), (draft, (58, 6, 20), 5)):
        lab[int(.68 * H):int(.86 * H), int(.06 * W):int(.16 * W)] = paper
        for i in range(5):
            top = int((.70 + .03 * i) * H)
            lab[top:top + 7, int(.07 * W) + (3 * i + shift) % 11:int(.15 * W) - (5 * i + shift) % 17] = (paper[0] - 45, 2, 4)
    return photo, draft


def region(what, box, **more):
    return {'what': what, 'box': box, 'mode': 'content', **more}


def old_paste(photo, draft, box):
    """keep_regions.py until 89d26ea: the photo plus one wide average of the change, in a soft box."""
    k = min(H, W) // 15
    y0, y1, x0, x1 = int(box[1] * H), int(box[3] * H), int(box[0] * W), int(box[2] * W)
    mask = np.zeros((H, W), np.float32)
    mask[y0:y1, x0:x1] = 1
    mask = blur(mask, 3)[..., None]
    return draft * (1 - mask) + (photo + np.stack([blur((draft - photo)[..., c], k) for c in range(3)], -1)) * mask


@pytest.mark.parametrize('box', [TWIG, FRUIT, LABEL])
def test_the_check_sees_what_the_owner_saw(box):
    photo, draft = flowers()
    assert trace(photo, draft, old_paste(photo, draft, box), box)[0] > LIMIT


def test_boxes_leave_no_trace_and_bring_the_detail_back():
    photo, draft = flowers()
    regions = [region('枝条', TWIG, may_go=True), region('果实', FRUIT, may_go=True), region('展签', LABEL)]
    result, records = keep_regions.put_back(photo, draft, regions)
    for r in records:
        assert r['trace'] <= LIMIT and 'flag' not in r and 'released' not in r and r['pasted'] > .02, r
        assert trace(photo, draft, result, r['box'])[0] <= LIMIT
    at = lambda lab, y0, y1, x0, x1: np.mean(lab[int(y0 * H):int(y1 * H), int(x0 * W):int(x1 * W)].reshape(-1, 3), 0)
    beside, away = at(result, .88, .91, .55, .65), at(result, .88, .91, .25, .40)
    assert np.linalg.norm(beside - away) < 2                                   # no yellow patch on the mat
    rough = lambda lab: (lab[..., 0] - blur(lab[..., 0], 2))[int(.12 * H):int(.2 * H), int(.2 * W):int(.27 * W)].std()
    assert rough(result) < 1.3 * rough(draft) and rough(photo) > 3 * rough(draft)     # the wall keeps one grain
    label = np.s_[int(.69 * H):int(.85 * H), int(.065 * W):int(.155 * W), 0]
    same = lambda lab: np.corrcoef(photo[label].ravel(), lab[label].ravel())[0, 1]
    assert same(result) > .98 > .95 > same(draft)                              # the photo's lettering, not G's


def test_boxes_over_one_thing_are_one_piece():
    photo, draft = flowers()
    halves = [[.18, .10, .33, .50], [.27, .10, .42, .50], [.25, .30, .40, .52]]
    result, records = keep_regions.put_back(photo, draft, [region('枝条', b) for b in halves])
    assert all(trace(photo, draft, result, b)[0] <= LIMIT for b in halves), records


@pytest.mark.parametrize('kind', ['step', 'line', 'grain'])
def test_the_check_knows_each_kind_of_trace(kind):
    rng = np.random.default_rng(2)
    photo = np.zeros((480, 640, 3), np.float32)
    photo[...] = (55, 2, 8)
    photo[..., 0] += rng.normal(0, .5, (480, 640))
    photo[240:, :, 0] -= 30
    plain, box = photo * np.float32([.9, 1, 1]), [.3, .3, .6, .7]
    final = plain.copy()
    inside = np.s_[144:336, 192:384]
    if kind == 'step':
        final[inside] += (5, 0, 0)
    elif kind == 'line':
        final[inside] = np.roll(plain, 5, 0)[inside]
    else:
        final[inside][..., 0] += rng.normal(0, 1.6, (192, 192))
    strength, at, found = trace(photo, plain, final, box)
    assert strength > LIMIT and 150 < at[0] < 430 and 100 < at[1] < 380
    assert found == 'grain' or kind != 'grain'
    assert trace(photo, plain, plain, box)[0] == 0


def test_light_that_g_moved_is_no_trace():
    photo, draft = flowers()
    assert trace(photo, photo, draft, [0, 0, 1, 1])[0] > LIMIT       # G against the photo: of course
    assert trace(photo, draft, draft, TWIG)[0] == 0                  # G's own picture has no join


def test_light_is_a_factor():
    """The relit photo keeps its contrast: no fog where G is brighter, nothing crushed where it is darker."""
    rng = np.random.default_rng(3)
    dark = np.zeros((200, 200, 3), np.float32)
    dark[..., 0] = 12 + blur(rng.normal(0, 12, (200, 200)).astype(np.float32), 1)
    spread = dark[..., 0].std()
    bright = follow(dark, dark + np.float32([40, 0, 0]), 12)
    assert bright[..., 0].mean() == pytest.approx(dark[..., 0].mean() + 40, abs=2) and bright[..., 0].std() > 2 * spread
    back = follow(bright, dark, 12)
    assert back[..., 0].min() >= 0 and back[..., 0].std() == pytest.approx(spread, rel=.35)


@pytest.mark.parametrize('what,genre,stays', [
    ('匾额', None, True), ('桌前展签及小字', None, True), ('Shop sign', None, True), ('店招', None, True), ('两块菜单的中英文、价格与版式', None, True), ('圆标及 MAISON KAYSER', None, True), ('桥边远处游人', None, True), ('柳后人形和位置', None, True),
    ('two people', None, True), ('孩子的脸', None, True), ('最高枝与花苞', None, False), ('台座上的三枚果实', None, False),
    ('主花团、花叶和花盘', None, False), ('人造灯', None, False), ('', None, False), ('青铜盉', None, False), ('青铜盉', 'museum', True)])
def test_what_may_never_be_left_to_g(what, genre, stays):
    assert look_route.must_stay(what, genre) is stays


def hopeless(monkeypatch):
    """Every join shows."""
    monkeypatch.setattr(keep_regions, 'trace', lambda *a, **k: (9.0, [5, 5], 'step'))


def test_what_may_go_is_let_go_and_the_rest_is_reported(monkeypatch):
    photo, draft = flowers()
    hopeless(monkeypatch)
    result, (twig, label) = keep_regions.put_back(photo, draft, [region('枝条', TWIG, may_go=True), region('展签', LABEL)])
    assert twig['released'] and twig['pasted'] == 0 and 'flag' not in twig
    assert label['flag'] == 'KEEP_SHOWS 9.0' and 'released' not in label and label['pasted'] > .5
    y0, y1, x0, x1 = int(.1 * H), int(.5 * H), int(.18 * W), int(.42 * W)
    assert np.array_equal(result[y0:y1, x0:x1], draft[y0:y1, x0:x1])


@pytest.mark.parametrize('what,verdict,label', [('店招', 'DELIVER_LOOK (a kept text or person would show as pasted)', '原片像素 + G 光色'),
                                                ('枝条', 'DELIVER_G_DIRECT', 'G 直出 + 细节贴回')])
def test_a_join_that_shows_is_never_delivered(monkeypatch, tmp_path, what, verdict, label):
    """Twigs are left as G drew them; lettering moves the whole photo to the original's pixels, where nothing is joined."""
    import sys
    import pipeline
    hopeless(monkeypatch)
    source, draft, _ = real_g('b2_10')
    # in this process, so that the patched check is the one that runs
    monkeypatch.setattr('g_first.tool', lambda name, *a: (__import__('ps_common').run_tool if name == 'keep_regions.py' else pipeline.tool)(name, *a))
    params, out, receipt = tmp_path / 'p.json', tmp_path / 'o.png', tmp_path / 'r.json'
    params.write_text(json.dumps({'keep': [region(what, [.4, .4, .6, .55])]}))
    monkeypatch.setattr(sys, 'argv', ['pipeline.py', *map(str, (source, draft, params, out, receipt)), '--g-direct', '--g-draw=1'])
    assert pipeline.main() == 0
    result = json.loads(receipt.read_text())
    assert result['verdict'] == verdict and result['summary']['label'] == label and out.exists()
    restore = result['steps']['g_first']['restore']
    assert (restore['shows'], restore['released'], restore['kept']) == (([what], [], [what]) if what == '店招' else ([], [what], []))


def some_boxes(case, count=8):
    """The same boxes on every run: up to `count` that do not touch, 4-25 % of a side."""
    rng, boxes = np.random.default_rng(sum(case.encode())), []
    for _ in range(500):
        w, h = rng.uniform(.05, .25), rng.uniform(.04, .20)
        x, y = rng.uniform(.03, .97 - w), rng.uniform(.03, .97 - h)
        new = [x, y, x + w, y + h]
        if all(new[0] > b[2] + .06 or new[2] < b[0] - .06 or new[1] > b[3] + .06 or new[3] < b[1] - .06 for b in boxes):
            boxes.append([round(v, 3) for v in new])
        if len(boxes) == count:
            break
    return boxes


def through_the_pipeline(tmp_path, name, source, draft, keep, *options):
    params, out, receipt = (tmp_path / f'{name}.{end}' for end in ('json', 'png', 'receipt.json'))
    params.write_text(json.dumps({'keep': keep}))
    run = run_tool('pipeline.py', source, draft, params, out, receipt, *options)
    assert run.returncode == 0, run.stderr
    result = json.loads(receipt.read_text())
    assert result['summary']['status'] == 'DELIVER', result['verdict']
    return result, srgb_to_lab(load_rgb(out))


def on_the_final(source, receipt, shape):
    """The photo cut to the final: the pipeline trims the few edge pixels G did not draw."""
    trim = receipt['steps'].get('g_first', {}).get('edge_trim') if receipt['verdict'] == 'DELIVER_G_DIRECT' else None
    left, top = trim['px_trimmed_left_top_right_bottom'][:2] if trim else (0, 0)
    photo = srgb_to_lab(load_rgb(source))[top:top + shape[0], left:left + shape[1]]
    assert photo.shape == shape
    return photo


NOISE = .4     # the finals are 8 bit, and the check sees each box's surroundings afresh


@pytest.mark.parametrize('case', ['b1_03', 'b1_04', 'b2_06', 'b2_08', 'b2_10', 'c1_04'])
def test_main_route_leaves_no_trace_wherever_the_boxes_are(tmp_path, case):
    source, draft, _ = real_g(case)
    boxes = some_boxes(case)
    direct = '--g-direct', '--g-draw=1'
    plain_receipt, plain = through_the_pipeline(tmp_path, 'plain', source, draft, [], *direct)
    receipt, final = through_the_pipeline(tmp_path, 'boxes', source, draft, [region('枝条', b) for b in boxes], *direct)
    assert plain_receipt['verdict'] == receipt['verdict'] == 'DELIVER_G_DIRECT' and plain.shape == final.shape
    restore, photo = receipt['steps']['g_first']['restore'], on_the_final(source, receipt, final.shape)
    assert restore['worst'] is None or restore['worst'] <= LIMIT
    assert len(restore['traces']) == len(boxes) and not restore['shows']
    strengths = [trace(photo, plain, final, b) for b in boxes]
    assert max(s[0] for s in strengths) <= LIMIT + NOISE, strengths


@pytest.mark.parametrize('case', ['b1_05', 'b2_06'])
def test_look_route_leaves_no_trace_wherever_the_boxes_are(tmp_path, case):
    from redraw_checks import keep_edges
    source, draft, _ = real_g(case)
    dark = darker(source, draft, tmp_path / 'dark.png')
    keep = [region('匾额' if i % 2 else '枝条', b) for i, b in enumerate(some_boxes(case, 6))]
    _, plain = through_the_pipeline(tmp_path, 'plain', source, dark, [], '--g-direct', '--g-draw=1')
    receipt, final = through_the_pipeline(tmp_path, 'boxes', source, dark, keep, '--g-direct', '--g-draw=1')
    assert receipt['verdict'].startswith('DELIVER_LOOK') and plain.shape == final.shape
    rgb = [picture(x) for x in (on_the_final(source, receipt, final.shape), final, plain)]
    edges = keep_edges(rgb[0], rgb[1], keep, rgb[2])
    assert max(e['step'] or 0 for e in edges) <= LIMIT + NOISE, edges


def test_quick_n_takes_no_notice_of_boxes(tmp_path):
    source, _, _ = real_g('b2_10')
    _, plain = through_the_pipeline(tmp_path, 'plain', source, source, [], '--quick-n')
    _, final = through_the_pipeline(tmp_path, 'boxes', source, source, [region('匾额', b) for b in some_boxes('b2_10')], '--quick-n')
    assert np.array_equal(plain, final)


def test_a_golden_mat_g_drew_brown_is_golden_again():
    photo, draft = flowers()
    held, area = hold(photo, draft)
    mat = np.s_[int(.75 * H):int(.9 * H), int(.24 * W):int(.5 * W)]
    hue = lambda lab: np.degrees(np.arctan2(*np.median(lab[mat].reshape(-1, 3), 0)[[2, 1]]))
    assert hue(photo) - hue(draft) > 15 and hue(photo) - hue(held) < TURN + 1.5
    assert np.median(held[mat][..., 0]) > np.median(draft[mat][..., 0]) + 8 and area > .05
    wall = np.s_[int(.05 * H):int(.5 * H), int(.5 * W):]             # a grey wall in warm light: the light is G's to choose
    assert np.abs(held[wall] - draft[wall]).max() < .5


def with_a_mat(folder, case, dark=False):
    """A real photo and its draft with a golden mat laid into both; in the draft it is brown, as G drew it on the phone.
    Returns the two files, the mat's place well inside its border, and its hue in the photo and in the draft."""
    from g_first import align_g
    source, generated, _ = real_g(case)
    photo = load_rgb(source)
    draft = align_g(photo, load_rgb(generated))[0]
    if dark:
        save_png(draft, folder / 'aligned.png')
        draft = load_rgb(darker(source, folder / 'aligned.png', folder / 'dark.png'))
    h, w = photo.shape[:2]
    y0, y1, x0, x1 = int(.62 * h), int(.80 * h), int(.25 * w), int(.75 * w)
    y, x = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    weave = 2.5 * np.sign(np.sin(x / 2.6)) + 1.5 * np.sin(y / 5)
    files, hues = [], []
    for name, rgb, (L, a, b) in (('photo.png', photo, (84, 4, 55)), ('draft.png', draft, (56, 26, 50))):
        lab = srgb_to_lab(rgb)
        lab[y0:y1, x0:x1] = np.stack([L + weave, np.full_like(x, a), np.full_like(x, b)], -1)
        save_png(picture(lab), folder / name)
        files.append(folder / name)
        hues.append(np.degrees(np.arctan2(b, a)))
    return files, (y0 + 25, y1 - 25, x0 + 25, x1 - 25), hues


@pytest.mark.parametrize('route,options,verdict,lifted', [
    ('direct', [], 'DELIVER_G_DIRECT', None),
    ('dark draft', [], 'DELIVER_LOOK (G draft too dark)', True),
    ('lettering shows', [], 'DELIVER_LOOK (a kept text or person would show as pasted)', False),
    ('exhibit', ['--genre=museum'], 'DELIVER_LOOK (keep boxes cover > 40 % of the frame)', False),
])
def test_a_golden_mat_stays_golden_on_every_route(monkeypatch, tmp_path, route, options, verdict, lifted):
    """2026-12-27, second phone run of the flower arrangement: G left the label out, the photo went to the look route, needed
    no lift there, and that one way through had no rule for the mat's own colour: golden (85 degrees) came out pink (61)."""
    import sys
    import pipeline
    (source, draft), (y0, y1, x0, x1), (golden, brown) = with_a_mat(tmp_path, 'b1_05', route == 'dark draft')
    keep = []
    if route == 'lettering shows':
        hopeless(monkeypatch)
        monkeypatch.setattr('g_first.tool', lambda name, *a: (__import__('ps_common').run_tool if name == 'keep_regions.py' else pipeline.tool)(name, *a))
        keep = [region('展签', [.1, .1, .3, .3])]
    if route == 'exhibit':
        keep = [region('展品', [.1, .1, .9, .95])]
    params, out, receipt = tmp_path / 'p.json', tmp_path / 'o.png', tmp_path / 'r.json'
    params.write_text(json.dumps({'keep': keep}))
    monkeypatch.setattr(sys, 'argv', ['pipeline.py', *map(str, (source, draft, params, out, receipt)), '--g-direct', '--g-draw=1', *options])
    assert pipeline.main() == 0
    result = json.loads(receipt.read_text())
    assert result['verdict'] == verdict
    if lifted is not None:
        assert result['steps']['look']['dark_floor']['lifted'] is lifted
    mat = srgb_to_lab(load_rgb(out))[y0:y1, x0:x1].reshape(-1, 3)
    hue = np.degrees(np.arctan2(*np.median(mat, 0)[[2, 1]]))
    assert golden - brown > 20 and golden - hue < TURN + 3, (golden, brown, hue)


@pytest.mark.parametrize('case', ['b1_03', 'b1_05', 'b2_05', 'b2_06', 'b2_10', 'c1_05'])
def test_look_route_leaves_colours_alone_that_did_not_turn(monkeypatch, tmp_path, case):
    """Lifted (b2_05) or not: without such a thing the own-colour rule changes no pixel of the final."""
    source, draft, _ = real_g(case)
    finals = [tmp_path / 'with.png', tmp_path / 'without.png']
    steps = look_route.run(source, [draft], {}, finals[0], 'test')
    assert steps['verdict'] == 'DELIVER_LOOK' and steps['own_colour'] == {'changed_area': 0.0}
    monkeypatch.setattr(look_route, 'hold', lambda photo, look: (look, 0.0))
    look_route.run(source, [draft], {}, finals[1], 'test')
    assert np.array_equal(*map(load_rgb, finals))


@pytest.mark.parametrize('case', ['b1_03', 'b1_05', 'b2_06', 'b2_07', 'b2_10', 'c1_04', 'c1_05'])
def test_colours_g_kept_are_left_alone(case):
    from g_first import align_g
    source, generated, _ = real_g(case)
    original = load_rgb(source)
    draft = srgb_to_lab(align_g(original, load_rgb(generated))[0])
    held, area = hold(srgb_to_lab(original), draft)
    assert held is draft and area == 0
