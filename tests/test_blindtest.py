"""tools/blindtest: batch planning, page output, alignment and scoring - on synthetic pictures only (no real photos)."""
import json, re, shutil, subprocess, sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

BT = Path(__file__).resolve().parent.parent / 'tools' / 'blindtest'
sys.path.insert(0, str(BT))
import bt_align  # noqa: E402
import make_set  # noqa: E402
import score  # noqa: E402


def scene(w=900, h=1200, seed=0):
    """A textured synthetic photo with plenty of corners for feature matching."""
    rng = np.random.default_rng(seed)
    img = np.zeros((h, w, 3), np.float32) + 0.35
    for _ in range(220):
        x0, y0 = rng.integers(0, w - 40), rng.integers(0, h - 40)
        x1, y1 = x0 + rng.integers(10, 140), y0 + rng.integers(10, 140)
        img[y0:y1, x0:x1] = rng.random(3) * 0.9 + 0.05
    img += rng.normal(0, 0.01, img.shape).astype(np.float32)
    return np.clip(img, 0, 1)


def save(arr, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    bt_align.to_image(arr).save(path, quality=95)


def make_data(tmp, n=5, shift=False):
    for i in range(n):
        base = scene(seed=i)
        cand = np.clip(base * 1.15, 0, 1)                    # brighter version
        if shift:
            cand = cand[40:-30, 25:-35]                      # and a slightly different frame
        d = tmp / 'photos' / f'p{i}'
        save(base, d / 'original.jpg')
        save(base * 0.9, d / 'v1.6.3.jpg')
        save(cand, d / 'cand.jpg')
    return tmp


# ---------- planning ----------

@pytest.mark.parametrize('n,sizes', [(14, [4, 4, 3, 3]), (12, [4, 4, 4]), (3, [3]), (1, [1])])
def test_plan_batches_sizes(n, sizes):
    import random
    b = make_set.plan_batches([f'x{i}' for i in range(n)], 10, random.Random(0))
    assert [len(x) for x in b] == sizes
    assert sorted(sum(b, [])) == sorted(f'x{i}' for i in range(n))


@pytest.mark.parametrize('photos,gap', [(['a', 'b', 'c', 'd'], 4), (['a', 'b', 'c'], 3), (['a', 'b'], 3), (['a'], 3)])
def test_order_batch_rules(photos, gap):
    import random
    items, g = make_set.order_batch(photos, random.Random(1))
    assert g == gap
    assert items[0][1] == 'pair'
    assert sum(1 for x in items if x[1] != 'pair') == 2
    for p in photos:
        pos = [i for i, x in enumerate(items) if x[0] == p and x[1] == 'pair']
        assert len(pos) == 2 and pos[1] - pos[0] >= gap
        swaps = [x[2] for x in items if x[0] == p and x[1] == 'pair']
        assert swaps[0] != swaps[1]                          # the two questions show opposite sides


# ---------- run output ----------

def test_make_set_writes_blind_pages(tmp_path):
    data = make_data(tmp_path, n=5)
    out = make_set.main(['--data', str(data), '--candidate', 'cand', '--baseline', 'v1.6.3', '--g-draft', 'same', '--seed', '3',
                         '--out', str(tmp_path / 'run'), '--inline'])
    key = json.loads((out / 'key.json').read_text(encoding='utf-8'))
    assert [len(b['photos']) for b in key['batches']] == [3, 2]
    for b in key['batches']:
        page = (out / f"batch{b['batch']}" / 'page' / 'index.html').read_text(encoding='utf-8')
        assert 'cand' not in page and 'v1.6.3' not in page and 'p0' not in page   # nothing gives the answer away
        names = [p.name for p in (out / f"batch{b['batch']}" / 'page' / 'img').iterdir()]
        assert all(re.fullmatch(r'[0-9a-f]{8}\.jpg', n) for n in names)
        assert len(names) == 2 * len(b['photos'])            # each picture stored once
        inline = (out / f"batch{b['batch']}" / f"batch{b['batch']}_inline.html").read_text(encoding='utf-8')
        assert 'data:image/jpeg;base64,' in inline
        assert sum(q['kind'] == 'sentinel' for q in b['questions']) == 2


def test_inline_pictures_are_capped(tmp_path):
    d = tmp_path / 'photos' / 'big'
    save(scene(2400, 3200, 7), d / 'v1.6.3.jpg')
    save(scene(2400, 3200, 7), d / 'cand.jpg')
    out = make_set.main(['--data', str(tmp_path), '--candidate', 'cand', '--baseline', 'v1.6.3', '--g-draft', 'same', '--seed', '1',
                         '--out', str(tmp_path / 'run'), '--inline', '--long-edge', '4000'])
    html = (out / 'batch1' / 'batch1_inline.html').read_text(encoding='utf-8')
    import base64, io
    uri = re.search(r'data:image/jpeg;base64,([A-Za-z0-9+/=]+)', html).group(1)
    assert max(Image.open(io.BytesIO(base64.b64decode(uri))).size) <= make_set.INLINE_LONG_EDGE


def test_missing_versions_are_skipped(tmp_path):
    data = make_data(tmp_path, n=2)
    save(scene(), tmp_path / 'photos' / 'only_original' / 'original.jpg')
    out = make_set.main(['--data', str(data), '--candidate', 'cand', '--baseline', 'v1.6.3', '--g-draft', 'same', '--seed', '1',
                         '--out', str(tmp_path / 'run')])
    key = json.loads((out / 'key.json').read_text(encoding='utf-8'))
    assert 'only_original' in key['skipped'] and key['photos'] == ['p0', 'p1']


def test_full_mode_uses_the_originals_aspect(tmp_path):
    d = tmp_path / 'photos' / 'c'
    save(scene(900, 1200, 2), d / 'original.jpg')
    save(scene(900, 1200, 2)[100:1000], d / 'v1.6.3.jpg')     # a cropped baseline
    save(scene(900, 1200, 2), d / 'cand.jpg')
    out = make_set.main(['--data', str(tmp_path), '--candidate', 'cand', '--baseline', 'v1.6.3', '--g-draft', 'same', '--seed', '1',
                         '--mode', 'full', '--out', str(tmp_path / 'run')])
    page = (out / 'batch1' / 'page' / 'index.html').read_text(encoding='utf-8')
    assert '"900 / 1200"' in page


# ---------- alignment ----------

def test_tone_mode_without_opencv_needs_the_same_frame(monkeypatch):
    monkeypatch.setattr(bt_align, 'cv2', None)
    a = scene(600, 800, 1)
    _, _, info = bt_align.same_frame(a, a.copy(), 'tone')
    assert 'no OpenCV' in info['method']
    with pytest.raises(bt_align.AlignError):
        bt_align.same_frame(a, a[50:-20, 10:-60], 'tone')


@pytest.mark.skipif(bt_align.cv2 is None, reason='needs OpenCV')
def test_tone_mode_aligns_a_different_frame():
    base = scene(900, 1200, 4)
    cand = np.clip(base[40:-30, 25:-35] * 1.1, 0, 1)
    a, b, info = bt_align.same_frame(base, cand, 'tone')
    assert a.shape == b.shape and info['share'] > 0.85
    diff = np.abs(a * 1.1 - b)[20:-20, 20:-20]
    assert np.median(diff) < 0.03                            # the warped picture lands on the reference


# ---------- scoring ----------

def key_for(photos):
    qs, n = [], 0
    for p in photos:
        for img1, img2 in (('cand', 'base'), ('base', 'cand')):
            n += 1
            qs.append({'q': f'1-{n:02d}', 'photo': p, 'kind': 'pair', 'img1': img1, 'img2': img2})
    for v in ('cand', 'base'):
        n += 1
        qs.append({'q': f'1-{n:02d}', 'photo': photos[0], 'kind': 'sentinel', 'img1': v, 'img2': v})
    return {'candidate': 'cand', 'baseline': 'base', 'mode': 'tone', 'batches': [{'batch': 1, 'photos': photos, 'questions': qs}]}


def answer(key, prefs, flags=None, sentinel='平'):
    lines = []
    for q in key['batches'][0]['questions']:
        if q['kind'] == 'sentinel':
            lines.append(f"{q['q']} {sentinel} 一致")
            continue
        want = prefs[q['photo']]
        if want == 'tie':
            lines.append(f"{q['q']} 平 -")
            continue
        pick = '1' if q['img1'] == want else '2'
        lines.append(f"{q['q']} {pick} {(flags or {}).get(q['photo'], '都能发')} 词")
    return score.parse('\n'.join(lines))


def test_gate_passes_on_a_clean_net_win():
    k = key_for(['a', 'b', 'c'])
    r = score.score(k, answer(k, {'a': 'cand', 'b': 'cand', 'c': 'base'}))
    assert r['totals'] == {'candidate_wins': 2, 'baseline_wins': 1, 'ties': 0}
    assert r['gate'] == 'pass' and not r['regressions']


def test_regression_blocks_the_gate():
    k = key_for(['a', 'b', 'c'])
    r = score.score(k, answer(k, {'a': 'cand', 'b': 'cand', 'c': 'base'}, flags={'c': '不想发'}))
    assert r['regressions'] == ['c'] and r['gate'] == 'fail'


def test_failed_sentinel_voids_the_batch():
    k = key_for(['a', 'b'])
    r = score.score(k, answer(k, {'a': 'cand', 'b': 'cand'}, sentinel='1'))
    assert r['batches'][0]['status'] == 'void' and r['gate'] == 'incomplete' and not r['photos']


def test_split_answers_are_a_tie():
    k = key_for(['a', 'b'])
    ans = answer(k, {'a': 'cand', 'b': 'cand'})
    first_b = next(q['q'] for q in k['batches'][0]['questions'] if q['photo'] == 'b')
    ans[first_b]['choice'] = '1' if ans[first_b]['choice'] == '2' else '2'
    r = score.score(k, ans)
    assert r['photos']['b']['verdict'] == 'tie (split)' and r['totals']['ties'] == 1


def test_parse_accepts_the_page_and_long_forms():
    a = score.parse('noise\n1-01 2 都能发 清透\n1-02 1 差的这张不想发 假\n1-03 平 一致\n1-04 2 两张都能发\n')
    assert a['1-01'] == {'choice': '2', 'usable': True, 'word': '清透', 'strength': '未标'}
    assert a['1-02']['usable'] is False and a['1-03']['usable'] is None and a['1-04']['usable'] is True


def test_missing_answers_are_incomplete():
    k = key_for(['a', 'b'])
    ans = answer(k, {'a': 'cand', 'b': 'cand'})
    ans.pop('1-01')
    r = score.score(k, ans)
    assert r['batches'][0]['status'] == 'incomplete' and r['gate'] == 'incomplete'


def protected_key(count, g_draft='new', gate='normal'):
    ids = [f'p{i}' for i in range(count)]
    key = key_for(['regular', *ids])
    key.update(protected={pid: f'意图 {pid}' for pid in ids}, g_draft=g_draft, gate=gate)
    return key


def protected_answers(key, choices, regular='cand'):
    lines, seen = [], {}
    for q in key['batches'][0]['questions']:
        if q['kind'] == 'sentinel':
            lines.append(f"{q['q']} 平 -")
            continue
        pid = q['photo']
        index = seen.get(pid, 0)
        winner, strength, usable = choices.get(pid, [(regular, '略好', '都能发')] * 2)[index]
        seen[pid] = index + 1
        pick = '平' if winner is None else '1' if q['img1'] == winner else '2'
        lines.append(f"{q['q']} {pick} {strength} {usable} -")
    return score.parse('\n'.join(lines))


SLIGHT_LOSS = ('base', '略好', '都能发')
CLEAR_LOSS = ('base', '明显', '都能发')
REJECTED = ('base', '略好', '不想发')
CAND_WIN = ('cand', '明显', '都能发')
TIE = (None, '', '')


@pytest.mark.parametrize('draft,picks,rules,warning', [
    ('same', [SLIGHT_LOSS, SLIGHT_LOSS], [2], False),
    ('new', [SLIGHT_LOSS, CLEAR_LOSS], [3], False),
    ('new', [SLIGHT_LOSS, SLIGHT_LOSS], [], True),
    ('new', [REJECTED, CAND_WIN], [1], False),
    ('new', [TIE, TIE], [], False),
    ('new', [('base', '', '都能发')] * 2, [], False),
    ('new', [('cand', '明显', '不想发'), TIE], [], False),
])
def test_protected_photo_individual_rules(draft, picks, rules, warning):
    key = protected_key(1, draft)
    result = score.score(key, protected_answers(key, {'p0': picks}))
    assert result['vetoes'] == ([{'photo': 'p0', 'rules': rules}] if rules else [])
    assert result['flags'] == ([{'photo': 'p0', 'reason': '略输'}] if warning else [])
    assert result['gate'] == ('fail' if rules else 'pass')
    assert list(result['normal']) == ['regular']
    assert result['protected']['p0']['intent'] == '意图 p0'
    report = score.report(result)
    assert report.splitlines()[0].startswith('结论：')
    assert ('警告：略输' in report) == warning
    assert ('\x1b[31m← 警告：略输\x1b[0m' in score.report(result, color=True)) == warning
    if picks == [SLIGHT_LOSS, CLEAR_LOSS]:
        assert '基准胜·明显' in report
    if result['protected']['p0'].get('strength') == '未标':
        assert '基准胜·' not in report


@pytest.mark.parametrize('count,losses,veto', [(3, 3, True), (3, 2, False), (2, 2, False)])
def test_new_draft_sweep_requires_all_and_at_least_three(count, losses, veto):
    key = protected_key(count)
    prefs = {pid: [SLIGHT_LOSS if i < losses else TIE] * 2 for i, pid in enumerate(key['protected'])}
    result = score.score(key, protected_answers(key, prefs))
    assert result['vetoes'] == ([{'photo': None, 'photos': list(key['protected']), 'rules': [4]}] if veto else [])
    assert len(result['flags']) == losses
    assert result['gate'] == ('fail' if veto else 'pass')


def test_parity_leans_and_protected_wins_do_not_change_net_score():
    key = protected_key(1, gate='parity')
    prefs = {'p0': [CAND_WIN] * 2, 'regular': [CAND_WIN, TIE]}
    result = score.score(key, protected_answers(key, prefs))
    assert result['gate'] == 'pass' and result['totals'] == {'candidate_wins': 0, 'baseline_wins': 0, 'ties': 1}
    assert result['leans'] == [{'photo': 'regular', 'towards': 'candidate'}]
    assert 'parity（只要求不比旧版差）' in score.report(result)
    assert '偏向信号（只看不计分）：regular 偏向候选' in score.report(result)
    assert score.score(key, protected_answers(key, {'regular': [REJECTED] * 2}))['gate'] == 'fail'
    key['gate'] = 'normal'
    assert score.score(key, protected_answers(key, prefs))['gate'] == 'fail'


def test_parse_mixed_answer_formats_and_legacy_strength_words():
    parsed = score.parse('1-01 2 明显 都能发 清透\n1-02 1 略好 不想发 -\n'
                         '1-03 1 都能发 明显\n1-04 2 略好\n1-05 平 一致\n')
    assert [a['strength'] for a in parsed.values()] == ['明显', '略好', '未标', '未标', '未标']
    assert parsed['1-02']['usable'] is False and parsed['1-02']['word'] is None
    assert parsed['1-03']['word'] == '明显' and parsed['1-04']['word'] == '略好'


def tiny_data(data, ids, baseline='base'):
    for pid in ids:
        folder = data / 'photos' / pid
        folder.mkdir(parents=True)
        Image.new('RGB', (64, 80), 'blue').save(folder / f'{baseline}.png')
        Image.new('RGB', (64, 80), 'red').save(folder / 'cand.png')


def test_protection_first_line_and_at_least_one_regular(tmp_path, capsys):
    tiny_data(tmp_path, ['p0', 'p1'])
    marker = tmp_path / 'photos/p0/PROTECTED'
    args = ['--data', str(tmp_path), '--candidate', 'cand', '--baseline', 'base',
            '--g-draft', 'new', '--mode', 'full', '--seed', '1']
    marker.write_text(' \n第二行', encoding='utf-8')
    with pytest.raises(SystemExit, match='请写一句意图'):
        make_set.main(args)
    marker.write_text('窗边留一束光\n第二行', encoding='utf-8')
    with pytest.raises(SystemExit, match='常规照片'):
        make_set.main(args + ['--ids', 'p0'])
    run = make_set.main(args + ['--inline'])
    key = json.loads((run / 'key.json').read_text(encoding='utf-8'))
    assert key['protected'] == {'p0': '窗边留一束光'}
    assert key['gate'] == 'normal' and key['g_draft'] == 'new' and key['holdout_run'] is None
    assert '受保护照片不足 3 张，规则 4 不生效' in capsys.readouterr().err
    for page in run.rglob('*.html'):
        assert '窗边留一束光' not in page.read_text(encoding='utf-8')


def test_holdout_repeat_is_blocked_and_forced_run_is_saved(tmp_path):
    tiny_data(tmp_path, ['p0', 'p1', 'unused'])
    (tmp_path / 'sets').mkdir()
    (tmp_path / 'sets/holdout.txt').write_text('# notes\n  p1  \n\np0\np1\n', encoding='utf-8')
    args = ['--data', str(tmp_path), '--candidate', 'cand', '--baseline', 'base',
            '--g-draft', 'same', '--set', 'holdout', '--gate', 'parity', '--seed', '1', '--mode', 'full']
    other = tmp_path / 'runs/other'
    other.mkdir(parents=True)
    (other / 'key.json').write_text('{"set":"holdout","candidate":"Cand"}', encoding='utf-8')
    lock = tmp_path / 'runs/.holdout-lock'
    lock.mkdir()
    with pytest.raises(SystemExit, match='正在出题'):
        make_set.main(args)
    lock.rmdir()
    first = make_set.main(args)
    with pytest.raises(SystemExit, match='--force-holdout'):
        make_set.main(args)
    second = make_set.main(args + ['--force-holdout'])
    assert first != second
    for index, path in enumerate((first, second), 1):
        key = json.loads((path / 'key.json').read_text(encoding='utf-8'))
        assert key['photos'] == ['p0', 'p1']
        assert (key['set'], key['gate'], key['holdout_run']) == ('holdout', 'parity', index)
    with pytest.raises(SystemExit, match='新的 --out'):
        make_set.main(args + ['--force-holdout', '--out', str(first), '--force'])


def test_holdout_missing_candidate_stops_before_creating_run(tmp_path):
    tiny_data(tmp_path, ['p0', 'p1', 'p2', 'regular'])
    for pid in ('p0', 'p1', 'p2'):
        (tmp_path / 'photos' / pid / 'PROTECTED').write_text('拍摄意图', encoding='utf-8')
    (tmp_path / 'photos/p2/cand.png').unlink()
    (tmp_path / 'sets').mkdir()
    (tmp_path / 'sets/holdout.txt').write_text('p0\np1\np2\nregular\n', encoding='utf-8')
    args = ['--data', str(tmp_path), '--candidate', 'cand', '--baseline', 'base',
            '--g-draft', 'new', '--mode', 'full']
    with pytest.raises(SystemExit, match='p2: missing cand'):
        make_set.main(args + ['--set', 'holdout'])
    assert list((tmp_path / 'runs').iterdir()) == []
    regular = make_set.main(args)
    key = json.loads((regular / 'key.json').read_text(encoding='utf-8'))
    assert key['skipped'] == {'p2': 'missing cand'}


def test_holdout_lists_all_unusable_photos(tmp_path, monkeypatch):
    tiny_data(tmp_path, ['unaligned'])
    (tmp_path / 'sets').mkdir()
    (tmp_path / 'sets/holdout.txt').write_text('missing\nunaligned\n', encoding='utf-8')

    def fail_alignment(*args):
        raise bt_align.AlignError('cannot align')

    monkeypatch.setattr(bt_align, 'same_frame', fail_alignment)
    with pytest.raises(SystemExit) as exc:
        make_set.main(['--data', str(tmp_path), '--candidate', 'cand', '--baseline', 'base',
                       '--g-draft', 'new', '--set', 'holdout'])
    assert 'missing: no such photo folder' in str(exc.value)
    assert 'unaligned: cannot align' in str(exc.value)
    assert list((tmp_path / 'runs').iterdir()) == []


def test_report_counts_unique_photos_when_vetoes_overlap():
    key = protected_key(3)
    choices = {'p0': [CLEAR_LOSS] * 2, 'p1': [SLIGHT_LOSS] * 2, 'p2': [SLIGHT_LOSS] * 2}
    result = score.score(key, protected_answers(key, choices))
    report = score.report(result)
    assert '3 张受保护照片触发否决（p0、p1、p2）' in report.splitlines()[0]
    assert '明显输、至少三张受保护照片全部基准胜' in report


def test_legacy_run_matches_pre_change_scoring(tmp_path):
    # Frozen projection from make_set.py at cf22570, seed 7. Shallow CI checkouts
    # use this historical key and the old score.py verdicts below.
    questions = [
        ('a', 'pair', 'cand', 'base'), ('b', 'pair', 'cand', 'base'),
        ('a', 'sentinel', 'base', 'base'), ('a', 'pair', 'base', 'cand'),
        ('c', 'pair', 'base', 'cand'), ('b', 'pair', 'base', 'cand'),
        ('c', 'sentinel', 'cand', 'cand'), ('c', 'pair', 'cand', 'base'),
    ]
    key = {'candidate': 'cand', 'baseline': 'base', 'mode': 'full', 'batches': [
        {'batch': 1, 'photos': ['c', 'a', 'b'], 'mirror_gap': 3, 'questions': [
            {'q': f'1-{i:02d}', 'photo': pid, 'kind': kind, 'img1': v1, 'img2': v2}
            for i, (pid, kind, v1, v2) in enumerate(questions, 1)
        ]},
    ]}
    run = tmp_path / 'old-run'
    run.mkdir()
    key_path = run / 'key.json'
    key_path.write_text(json.dumps(key), encoding='utf-8')
    repo = BT.parents[1]
    old_rev = subprocess.run(['git', 'cat-file', '-e', 'cf22570^{commit}'], cwd=repo, capture_output=True)
    if old_rev.returncode == 0:
        old_tools = tmp_path / 'old-tools'
        old_tools.mkdir()
        for name in ('make_set.py', 'score.py', 'bt_align.py', 'page_template.html'):
            (old_tools / name).write_bytes(subprocess.check_output(
                ['git', 'show', f'cf22570:tools/blindtest/{name}'], cwd=repo))
        data = tmp_path / 'data'
        tiny_data(data, ['a', 'b', 'c'])
        subprocess.run([sys.executable, str(old_tools / 'make_set.py'), '--data', str(data),
                        '--out', str(run), '--force', '--candidate', 'cand',
                        '--baseline', 'base', '--mode', 'full', '--seed', '7'], check=True)
    else:
        old_tools = None

    legacy = ('1-01 1 都能发 清透\n1-02 1 都能发 -\n1-03 平 一致\n1-04 2 都能发 -\n'
              '1-05 1 都能发 -\n1-06 2 都能发 -\n1-07 平 一致\n1-08 2 都能发 -\n')
    manual_note = legacy.replace('1-05 1 都能发 -', '1-05 1 明显 不想发')
    answer_path = tmp_path / 'answers.txt'
    cases = [
        (legacy, 'pass', {'a': 'candidate', 'b': 'candidate', 'c': 'baseline'}),
        (manual_note, 'pass',
         {'a': 'candidate', 'b': 'candidate', 'c': 'baseline'}),
        (legacy.replace('1-08 2 都能发', '1-08 2 不想发'), 'fail',
         {'a': 'candidate', 'b': 'candidate', 'c': 'baseline'}),
        (legacy.replace('1-06 2 都能发', '1-06 1 都能发'), 'fail',
         {'a': 'candidate', 'b': 'tie (split)', 'c': 'baseline'}),
        (legacy.replace('1-07 平 一致', '1-07 1 都能发'), 'incomplete', {}),
    ]
    for text, gate, verdicts in cases:
        answer_path.write_text(text, encoding='utf-8')
        if old_tools is not None:
            old = subprocess.run([sys.executable, str(old_tools / 'score.py'), '--run', str(run),
                                  '--answers', str(answer_path)], capture_output=True)
            assert old.returncode == {'pass': 0, 'fail': 1, 'incomplete': 2}[gate]
            result = json.loads((run / 'result.json').read_text(encoding='utf-8'))
            assert (result['gate'], {pid: p['verdict'] for pid, p in result['photos'].items()}) == (gate, verdicts)
        assert score.main(['--run', str(run), '--answers', str(answer_path)]) == {
            'pass': 0, 'fail': 1, 'incomplete': 2,
        }[gate]
        result = json.loads((run / 'result.json').read_text(encoding='utf-8'))
        assert (result['gate'], {pid: p['verdict'] for pid, p in result['photos'].items()}) == (gate, verdicts)
        if text == manual_note:
            assert result['photos']['c']['words'] == ['明显 不想发']
            assert not result['regressions']


def run_answer_page(tmp_path, count, checks):
    page = tmp_path / 'test.html'
    make_set.write_page(page, '测试', [{'q': f'1-0{i}', 'ar': '1 / 1', 'a': 'a', 'b': 'b'}
                                       for i in range(1, count + 1)], {'a': 'a.jpg', 'b': 'b.jpg'}, '')
    script = re.search(r'<script>(.*?)</script>', page.read_text(encoding='utf-8'), re.S)[1]
    # Minimal DOM for the real page script. Layout is checked in a browser separately.
    dom = """
const assert = require('node:assert/strict');
function element() {
  return {style: {}, classList: {toggle(name, on) { this[name] = on; }},
    addEventListener(name, cb) { this[name] = () => { if (!this.disabled) cb(); }; },
    append(...children) { this.children = children; }};
}
const elements = {};
const get = id => elements[id] ??= element();
global.document = {getElementById: get, createElement: element};
global.Image = class {};
global.window = {scrollTo() {}};
"""
    subprocess.run(['node', '-'], input=dom + script + checks, text=True, check=True)


@pytest.mark.skipif(shutil.which('node') is None, reason='needs Node to execute the page JavaScript')
def test_answer_page_requires_both_rows_and_allows_strength_override(tmp_path):
    run_answer_page(tmp_path, 3, """
get('frame').click();
get('b2').click();
assert.equal(get('strength').hidden, false);
assert.equal(get('usable').hidden, false);
assert.equal(get('nx').disabled, true);
get('u1').click();
assert.equal(get('nx').disabled, true);
get('u0').click();
assert.equal(get('s2').classList.sel, true);
assert.equal(get('nx').disabled, false);
get('s1').click();
assert.equal(get('s2').classList.sel, false);
assert.equal(get('s1').classList.sel, true);
get('nx').click();
get('frame').click();
get('b1').click();
get('s2').click();
assert.equal(get('nx').disabled, true);
get('u1').click();
get('nx').click();
get('frame').click();
get('b0').click();
assert.equal(get('strength').hidden, true);
assert.equal(get('usable').hidden, true);
assert.equal(get('nx').disabled, false);
get('nx').click();
assert.equal(get('app').children[1].textContent,
             '1-01 2 略好 不想发 -\\n1-02 1 明显 都能发 -\\n1-03 平 -');
""")


@pytest.mark.skipif(shutil.which('node') is None, reason='needs Node to execute the page JavaScript')
def test_answer_page_restores_manual_strength_after_correcting_usability(tmp_path):
    run_answer_page(tmp_path, 3, """
get('frame').click();
get('b1').click();
get('s1').click();
get('u0').click();
assert.equal(get('s2').classList.sel, true);
get('u1').click();
assert.equal(get('s1').classList.sel, true);
get('nx').click();

get('frame').click();
get('b1').click();
get('u0').click();
get('u1').click();
assert.equal(get('s2').classList.sel, false);
assert.equal(get('nx').disabled, true);
get('s2').click();
get('nx').click();

get('frame').click();
get('b1').click();
get('u0').click();
get('s1').click();
get('u0').click();
assert.equal(get('s1').classList.sel, true);
get('u1').click();
assert.equal(get('s1').classList.sel, true);
get('nx').click();
assert.equal(get('app').children[1].textContent,
             '1-01 1 略好 都能发 -\\n1-02 1 明显 都能发 -\\n1-03 1 略好 都能发 -');
""")
