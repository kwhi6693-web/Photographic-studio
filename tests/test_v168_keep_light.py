"""v1.6.8: a keep box must not show as a patch when the too-dark protection lifts the photo.
2026-12-26, flower arrangement on a grey wall: every keep box counted as lettering and was held at the photo's own
brightness, also the ones around bare twigs. The wall in two boxes stayed 17 and 16 L* brighter than the wall around them,
and the receipt still said DELIVER. That photo is not in the repository; the same boxes are put on drawn scenes and on
real photos here."""
import json
import shutil
import subprocess
import sys

import numpy as np
import pytest

from conftest import PKG, ROOT
import look_finish
import look_route
import pipeline
from ps_common import load_rgb, save_png, srgb_to_lab
from redraw_checks import EDGE_STOP, keep_edges
from test_v165 import real_g
from test_v168_look_finish import darker, picture

TWIG = [.30, .15, .55, .45]


def wall(tmp_path, sign=None):
    """A grey wall with thin twigs; the look sinks it to under half. sign: (box, L*) of a flat board, no lettering."""
    rng = np.random.default_rng(4)
    photo = np.zeros((480, 640, 3), np.float32)
    photo[...] = (50, 1, 4)
    photo[..., 0] += np.linspace(4, -4, 480)[:, None] + rng.normal(0, .6, (480, 640))
    for y, x in ((60, 180), (120, 60), (180, 420)):
        photo[y:y + 5, x:x + 160] = (30, 4, 10)
        photo[y:y + 110, x + 70:x + 76] = (32, 4, 10)
    if sign:
        (x0, y0, x1, y1), level = sign
        photo[int(y0 * 480):int(y1 * 480), int(x0 * 640):int(x1 * 640)] = (level, 3, 12)
    look = photo.copy()
    look[..., 0] *= .38
    paths = tmp_path / 'photo.png', tmp_path / 'draft.png'
    save_png(picture(photo), paths[0])
    save_png(picture(look), paths[1])
    return paths


def look(paths, keep, out):
    steps = look_route.run(str(paths[0]), [str(paths[1])], {'keep': keep}, str(out), 'test')
    return steps, load_rgb(out) if out.exists() else None


def keep(what, box):
    return {'what': what, 'box': box, 'mode': 'content'}


@pytest.fixture
def aligned(monkeypatch):
    """The drawn wall has too little structure to register; draft and photo already share one grid."""
    monkeypatch.setattr(look_finish, 'register', lambda *a: (np.eye(3), 200))

    def transfer(name, *args):
        if name != 'look_transfer.py':
            return pipeline.tool(name, *args)
        shutil.copyfile(args[1], args[2])
        return {'verdict': 'DONE'}
    monkeypatch.setattr(look_route, 'tool', transfer)


@pytest.mark.parametrize('what', ['最高枝梢', '右上枝梢', '桌上三枚果实', '花器、叶尖和底座', '左侧岸边人影', 'bare twigs', ''])
def test_box_without_lettering_changes_nothing(aligned, tmp_path, what):
    paths = wall(tmp_path)
    free, plain = look(paths, [], tmp_path / 'free.png')
    steps, boxed = look(paths, [keep(what, TWIG)], tmp_path / 'boxed.png')
    assert free['dark_floor']['lifted'] and steps['verdict'] == 'DELIVER_LOOK'
    assert np.array_equal(plain, boxed)
    assert steps['keep_edges']['signs'] == []


@pytest.mark.parametrize('case', ['b2_06', 'b1_05'])
def test_real_photo_with_twig_boxes_is_the_same_as_without(tmp_path, case):
    source, draft, _ = real_g(case)
    paths = source, darker(source, draft, tmp_path / 'dark.png')
    free, plain = look(paths, [], tmp_path / 'free.png')
    steps, boxed = look(paths, [keep('枝梢', [.2, .1, .45, .35]), keep('果实', [.5, .5, .8, .7])], tmp_path / 'boxed.png')
    assert ('photo_grade' in free or free['dark_floor']['lifted']) and np.array_equal(plain, boxed)


@pytest.mark.parametrize('what,sign', [
    ('匾额', True), ('左联', True), ('城楼匾额', True), ('右侧灯旁的小牌', True), ('左上楼身白色中外文标识及图案', True),
    ('桌面展签及全部文字', True), ('門額', True), ('Shop sign', True), ('caption label', True), ('lettering on the vase', True),
    ('最高枝梢', False), ('桌上三枚果实', False), ('柳后人形和位置', False), ('牌坊', False), ('牌楼上的匾', True),
    ('design vase', False), ('signature flowers', False), ('', False)])
def test_what_counts_as_lettering(what, sign):
    assert look_route.is_sign(what) is sign


def test_dark_sign_in_the_dark_is_still_not_darker_than_in_the_photo(aligned, tmp_path):
    """The rule the boxes were made for: a dim plaque under dark eaves."""
    box = [.40, .30, .60, .42]
    paths = wall(tmp_path)
    for path, eaves, board in ((paths[0], 9, 42), (paths[1], 3, 16)):
        lab = srgb_to_lab(load_rgb(path))
        lab[int(.2 * 480):int(.52 * 480), int(.3 * 640):int(.7 * 640)] = (eaves, 1, 2)
        lab[int(.32 * 480):int(.40 * 480), int(.42 * 640):int(.58 * 640)] = (board, 3, 12)
        save_png(picture(lab), path)
    steps, result = look(paths, [keep('匾额', box)], tmp_path / 'o.png')
    face = np.s_[165:182, 280:360]
    before, after = (srgb_to_lab(x)[..., 0][face].mean() for x in (load_rgb(paths[0]), result))
    assert steps['dark_floor']['lifted'] and after > before - 1
    assert steps['keep_edges']['signs'] == ['匾额'] and steps['keep_edges']['released'] == []


def test_sign_box_that_takes_in_wall_is_let_go_instead_of_leaving_a_patch(aligned, tmp_path):
    board = (.38, .24, .47, .34)
    paths = wall(tmp_path, sign=(board, 60))
    steps, result = look(paths, [keep('匾额', TWIG)], tmp_path / 'o.png')
    assert steps['verdict'] == 'DELIVER_LOOK' and steps['keep_edges']['released'] == ['匾额']
    assert steps['keep_edges']['worst'] < 2
    _, free = look(paths, [], tmp_path / 'free.png')
    assert np.array_equal(result, free)


def patched(photo, box, lift):
    lab = srgb_to_lab(photo)
    h, w = lab.shape[:2]
    lab[..., 0] -= 18
    lab[int(box[1] * h):int(box[3] * h), int(box[0] * w):int(box[2] * w), 0] += lift
    return picture(lab)


@pytest.mark.parametrize('lift', [0, 8, 15, -15])
def test_edge_check_reads_the_step_at_the_box(tmp_path, lift):
    photo = load_rgb(wall(tmp_path)[0])
    report = keep_edges(photo, patched(photo, TWIG, lift), [keep('最高枝梢', TWIG)])
    assert report[0]['what'] == '最高枝梢' and report[0]['step'] == pytest.approx(abs(lift), abs=1)
    assert report[0]['dL'] == pytest.approx(lift, abs=1)


def test_edge_check_ignores_an_object_that_fills_its_box(tmp_path):
    photo = load_rgb(wall(tmp_path, sign=(TWIG, 20))[0])
    assert keep_edges(photo, patched(photo, TWIG, 12), [keep('展签', TWIG)])[0]['step'] is None


def test_visible_patch_is_not_delivered(monkeypatch, tmp_path):
    """Whatever leaves the patch: the finish is replaced by one that does what the old one did."""
    source, draft, _ = real_g('b2_10')
    dark = darker(source, draft, tmp_path / 'dark.png')
    box = [.05, .05, .35, .30]
    real = look_finish.finish

    def old(original, g, looked, boxes=(), pictures=None):
        out, report = real(original, g, looked, ())
        h, w = out.shape[:2]
        lab = srgb_to_lab(out)
        lab[int(box[1] * h):int(box[3] * h), int(box[0] * w):int(box[2] * w), 0] += 15
        return picture(lab), report
    monkeypatch.setattr(look_route, 'finish', old)
    params, out, receipt = tmp_path / 'p.json', tmp_path / 'o.png', tmp_path / 'r.json'
    params.write_text(json.dumps({'keep': [keep('最高枝梢', box)]}))
    monkeypatch.setattr(sys, 'argv', ['pipeline.py', *map(str, (source, dark, params, out, receipt)), '--g-direct', '--g-draw=1'])
    assert pipeline.main() == 0
    result = json.loads(receipt.read_text())
    edges = result['steps']['look']['keep_edges']
    assert edges['worst'] > EDGE_STOP and edges['worst_what'] == '最高枝梢'
    assert result['steps']['look']['verdict'].startswith('FAILED: keep box stands out')
    assert result['verdict'].startswith('DELIVER_QUICK_N') and '最高枝梢' in result['verdict']
    assert result['summary']['label'] == 'N 直出'


def test_good_photos_pass_the_edge_check_wherever_the_boxes_are(tmp_path):
    source, draft, _ = real_g('b2_06')
    paths = source, darker(source, draft, tmp_path / 'dark.png')
    rng = np.random.default_rng(1)
    boxes = []
    for _ in range(40):
        size = rng.uniform(.05, .3, 2)
        x, y = rng.uniform(0, 1 - size)
        boxes.append([x, y, x + size[0], y + size[1]])
    steps, result = look(paths, [], tmp_path / 'o.png')
    report = keep_edges(load_rgb(source), result, [keep('x', b) for b in boxes])
    assert max(r['step'] or 0 for r in report) < 4


def git(folder, *args):
    return subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@example.com', '-c', 'commit.gpgsign=false', *args],
                          cwd=folder, check=True, capture_output=True, text=True).stdout.strip()


def quick(folder, tmp_path):
    source, _, _ = real_g('b2_10')
    params, receipt = tmp_path / 'p.json', tmp_path / 'r.json'
    params.write_text('{}')
    subprocess.run([sys.executable, '-B', str(folder / 'optional' / 'pipeline.py'), str(source), str(source), str(params),
                    str(tmp_path / 'o.png'), str(receipt), '--quick-n'], check=True, capture_output=True)
    return json.loads(receipt.read_text())


@pytest.fixture
def repository(tmp_path):
    folder = tmp_path / 'repo'
    shutil.copytree(PKG, folder / 'photographic-studio', ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copy(ROOT / '.gitattributes', folder)
    git(folder, 'init', '--quiet')
    git(folder, 'add', '-A')
    git(folder, 'commit', '--quiet', '-m', 'package')
    return folder


def test_receipt_names_the_commit_of_a_packaged_zip(repository, tmp_path):
    subprocess.run(['git', 'archive', '--format=zip', f'--output={tmp_path / "p.zip"}', 'HEAD', 'photographic-studio'],
                   cwd=repository, check=True)
    shutil.unpack_archive(tmp_path / 'p.zip', tmp_path / 'unpacked')
    result = quick(tmp_path / 'unpacked' / 'photographic-studio', tmp_path)
    assert result['summary']['commit'] == git(repository, 'rev-parse', 'HEAD')[:12]


def test_receipt_names_the_commit_of_a_checkout_and_marks_changed_code(repository, tmp_path):
    package = repository / 'photographic-studio'
    commit = git(repository, 'rev-parse', 'HEAD')[:12]
    assert quick(package, tmp_path)['summary']['commit'] == commit
    with open(package / 'optional' / 'quick_n.py', 'a') as script:
        script.write('\n# changed\n')
    assert quick(package, tmp_path)['summary']['commit'] == commit + '+changed'


def test_unknown_commit_is_said_not_guessed(tmp_path):
    folder = tmp_path / 'other' / 'skill'
    shutil.copytree(PKG, folder, ignore=shutil.ignore_patterns('__pycache__'))
    assert quick(folder, tmp_path)['summary']['commit'] == 'unknown'
    git(tmp_path / 'other', 'init', '--quiet')                 # someone's own repository around the copy
    git(tmp_path / 'other', 'add', '-A')
    git(tmp_path / 'other', 'commit', '--quiet', '-m', 'mine')
    assert quick(folder, tmp_path)['summary']['commit'] == 'unknown'


def test_the_note_about_quick_n_goes_when_the_look_route_delivers(tmp_path, monkeypatch):
    """v1.6.9: a phone receipt said "delivered by quick N" although the original's pixels with G's light were delivered."""
    import json
    import sys

    import g_first
    import look_route
    import pipeline
    note = [g_first.QUICK_N]
    steps = {'g_first': {'verdict': 'FALLBACK: cannot align', 'next': note}}
    monkeypatch.setattr(g_first, 'run', lambda *a, **k: {'verdict': 'FALLBACK: cannot align', 'steps': steps, 'next': note})
    monkeypatch.setattr(look_route, 'triggers', lambda *a: {'straight_to_look': False})
    monkeypatch.setattr(look_route, 'run', lambda *a, **k: {'verdict': 'DELIVER_LOOK'})
    for name in ('photo.png', 'g.png', 'out.png'):
        (tmp_path / name).write_bytes(name.encode())
    (tmp_path / 'p.json').write_text('{}')
    monkeypatch.setattr(sys, 'argv', ['pipeline.py', *(str(tmp_path / n) for n in ('photo.png', 'g.png', 'p.json', 'out.png', 'r.json')),
                                      '--g-direct', '--g-draw=2'])
    pipeline.main()
    receipt = json.loads((tmp_path / 'r.json').read_text(encoding='utf-8'))
    assert receipt['verdict'].startswith('DELIVER_LOOK')
    assert receipt['next'] == [] and receipt['steps']['g_first']['next'] == []
