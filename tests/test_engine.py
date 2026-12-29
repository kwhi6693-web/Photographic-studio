"""The engine runs the skill's main route without an agent. Offline here: the replay provider answers from recorded real runs
(tests/fixtures/real_g). Network providers are only checked for 'not configured' behaviour: no key, no call."""
import json
import shutil
import sys

import numpy as np
import pytest
from PIL import Image

from conftest import PKG, ROOT

sys.path.insert(0, str(ROOT / 'engine'))
from studio_engine import Studio, load_config  # noqa: E402,F401
from studio_engine import prompts  # noqa: E402
from studio_engine.cli import selftest  # noqa: E402
from studio_engine.config import EngineConfig, ProviderConfig  # noqa: E402
from studio_engine.providers.base import ProviderError  # noqa: E402

REAL_G = ROOT / 'tests' / 'fixtures' / 'real_g'


def replay_cfg(name):
    cfg = EngineConfig()
    cfg.vision = ProviderConfig(name='replay'); cfg.editor = ProviderConfig(name='replay')
    cfg.replay_dir = str(REAL_G / name)
    return cfg


def original(name):
    return next((REAL_G / name).glob('original.*'))


def pixels(path):
    return np.asarray(Image.open(path).convert('RGB'))


@pytest.mark.parametrize('name,label', [('b2_10', 'G 直出 + 细节贴回'), ('b1_01', '原片像素 + G 光色')])
def test_engine_delivers_what_the_skill_command_delivers(tmp_path, name, label):
    """v3.0.0: the installed skill's own command, so the phone and the engine give the same photo for the same draft."""
    from test_v165 import run_pipeline
    r = Studio(replay_cfg(name)).run(original(name), tmp_path / 'out')
    assert r.status == 'done', r.reason
    assert r.route.startswith(label)
    rec = json.loads((tmp_path / 'out' / 'receipt.json').read_text(encoding='utf-8'))
    assert rec['g_calls'] == 1 and [s['step'] for s in rec['steps']] == ['brief', 'g1', 'draw 1']
    params = tmp_path / 'params.json'
    params.write_text((tmp_path / 'out' / 'params.json').read_text(encoding='utf-8'), encoding='utf-8')
    run_pipeline(original(name), REAL_G / name / 'g.png', params, tmp_path / 'by_hand.png', tmp_path / 'by_hand.json', '--g-direct', '--g-draw=1')
    assert np.array_equal(pixels(r.final), pixels(tmp_path / 'by_hand.png'))


def test_the_prompt_is_the_skills_own():
    """No second copy that can fall behind: every line of the prompt in SKILL.md is in the engine's."""
    page = (PKG / 'SKILL.md').read_text(encoding='utf-8')
    sunny = prompts.g_prompt({'subject': 'the old wall', 'moves': ['cooler shade'], 'real_gloss': True})
    for line in prompts.template().splitlines():
        assert line in page
        assert ('<第 1 步' in line) or line in sunny
    assert 'gather on the old wall' in sunny and '; cooler shade.' in sunny
    assert 'real glaze' in sunny
    assert '<' not in sunny and '`' not in sunny

    flat = prompts.g_prompt({'subject': 'the bridge', 'light': 'flat', 'grey_sky': True, 'mostly_dark': True})
    assert 'no spotlight' in flat and 'side light' not in flat
    assert 'overcast sky smooth' in flat and 'local contrast' not in flat


def test_a_sentence_missing_from_the_skill_is_an_error(tmp_path):
    for name in ('SKILL.md',):
        text = (PKG / name).read_text(encoding='utf-8').replace('keep the real glaze', 'Something else')
        (tmp_path / name).write_text(text, encoding='utf-8')
    with pytest.raises(prompts.PromptError):
        prompts.g_prompt({'real_gloss': True}, tmp_path)


def test_the_reader_gets_the_skills_reading_rules():
    text = prompts.brief_system()
    for part in ('四边检查', '最值钱的一点', '暖光纪实', '不给主角另加一束光', '框景是园林的语言'):
        assert part in text


def test_brief_is_cleaned():
    b = prompts.clean_brief({'genre': 'portrait?', 'light': 'x', 'portrait': 'yes', 'moves': ['a.', '', 'b', 'c', 'd'],
                             'keep': [{'what': 'sign', 'box': [0.1, 0.1, 0.3, 1.4]}, {'what': 'empty', 'box': [0.2, 0.2, 0.2, 0.3]}, 'x'],
                             'crop': {'rotate': 40, 'box': [0, 0, 1, 1], 'reason': 'r'}})
    assert b['genre'] == 'landscape' and b['light'] == 'directional' and b['portrait'] is False
    assert b['moves'] == ['a', 'b'] and b['keep'] == [{'what': 'sign', 'box': [0.1, 0.1, 0.3, 1.0], 'mode': 'content'}]
    assert b['reframe'] == {'rotate': 5.0}
    assert prompts.clean_brief({})['reframe'] == {}
    assert prompts.clean_brief({'crop': {'box': [0, 0, 1, .8]}})['reframe'] == {'box': [0, 0, 1, .8], 'allow_aspect_change': True}


def test_portraits_stop_before_any_picture_is_made(tmp_path):
    d = tmp_path / 'case'; shutil.copytree(REAL_G / 'b1_01', d)
    (d / 'brief.json').write_text(json.dumps({'portrait': True}))
    cfg = replay_cfg('b1_01'); cfg.replay_dir = str(d)
    r = Studio(cfg).run(original('b1_01'), tmp_path / 'out')
    assert r.status == 'unsupported' and r.receipt['g_calls'] == 0


def test_a_second_draft_is_asked_for_and_used(tmp_path):
    """The first draft shows another scene: draw 2 with the reason the command gave, never a third."""
    d = tmp_path / 'case'; d.mkdir()
    shutil.copy(REAL_G / 'b2_08' / 'g.png', d / 'g1.png'); shutil.copy(REAL_G / 'b2_10' / 'g.png', d / 'g2.png')
    (d / 'params.json').write_text('{}')
    cfg = replay_cfg('b2_10'); cfg.replay_dir = str(d)
    r = Studio(cfg).run(original('b2_10'), tmp_path / 'out')
    assert r.status == 'done' and r.route.startswith('G 直出')
    assert r.receipt['g_calls'] == 2 and r.receipt['tool']['g_draw'] == 2
    assert r.receipt['tool']['redraw_reason'].startswith('code:')


def test_without_a_draft_the_photo_is_edited_directly(tmp_path):
    studio = Studio(replay_cfg('b2_10'))

    def fails(*a):
        raise ProviderError('HTTP 500')
    studio.editor.edit = fails
    r = studio.run(original('b2_10'), tmp_path / 'out')
    assert r.status == 'done' and r.route.startswith('N 直出')
    assert any('HTTP 500' in s.get('error', '') for s in r.receipt['steps'])


def test_missing_key_is_reported_not_called(tmp_path, monkeypatch):
    monkeypatch.delenv('OPENAI_API_KEY', raising=False)
    cfg = EngineConfig()
    cfg.vision = ProviderConfig(name='openai', model='any'); cfg.editor = ProviderConfig(name='openai', model='any')
    r = Studio(cfg).run(original('b1_01'), tmp_path / 'out')
    assert r.status == 'failed' and 'not configured' in r.reason and 'OPENAI_API_KEY' in r.reason
    rep = selftest(tmp_path / 'none.toml')
    assert 'NOT CONFIGURED' in rep['vision']['status'] and rep['tools_found']


def test_eval_harness_writes_sheets_and_summary(tmp_path):
    from studio_engine.eval import evaluate
    sdir = tmp_path / 'set'; sdir.mkdir()
    Image.open(original('b2_10')).save(sdir / 'b2_10.jpg', quality=95)
    rows = evaluate(sdir, tmp_path / 'res', runs=2, studio_factory=lambda p: Studio(replay_cfg('b2_10')))
    assert rows[0]['run1_status'] == 'done' and rows[0]['run_diff_max'] == 0.0   # same G -> identical output (deterministic)
    assert (tmp_path / 'res' / 'sheets' / 'b2_10.jpg').exists() and (tmp_path / 'res' / 'summary.md').exists()


def test_service_upload_poll_download_delete(tmp_path, monkeypatch):
    pytest.importorskip('fastapi'); pytest.importorskip('httpx')
    import time
    monkeypatch.setenv('STUDIO_DATA', str(tmp_path / 'jobs'))
    sys.path.insert(0, str(ROOT / 'engine'))
    import importlib
    import service.app as svc
    importlib.reload(svc)
    svc.studio_factory = lambda: Studio(replay_cfg('b2_10'))
    from fastapi.testclient import TestClient
    c = TestClient(svc.app)
    r = c.post('/jobs', files={'photo': ('p.jpg', original('b2_10').read_bytes(), 'image/jpeg')})
    jid = r.json()['id']
    for _ in range(600):
        s = c.get(f'/jobs/{jid}').json()
        if s['status'] in ('done', 'failed', 'unsupported'): break
        time.sleep(1)
    assert s['status'] == 'done', s
    assert c.get(f'/jobs/{jid}/result').status_code == 200
    assert c.delete(f'/jobs/{jid}').status_code == 200 and c.get(f'/jobs/{jid}').status_code == 404
    assert c.post('/jobs', files={'photo': ('p.gif', b'x', 'image/gif')}).status_code == 415


@pytest.mark.parametrize('name,full', [('b1_01', True), ('b2_10', False)])
def test_large_photo_comes_back_at_full_resolution(tmp_path, name, full):
    """v2.1.0: the tools work at work_size; light and colour are carried back to the size of the photo. v3.0.0: the crop follows
    there. What AI redrew cannot be carried back without showing twice: that photo is delivered at the working size."""
    d = tmp_path / 'case'; shutil.copytree(REAL_G / name, d)
    (d / 'params.json').write_text(json.dumps({'reframe': {'box': [0, 0, .85, 1], 'allow_aspect_change': True}}))
    cfg = replay_cfg(name); cfg.replay_dir = str(d); cfg.work_size = 1200
    src = original(name)
    large = tmp_path / 'large.jpg'
    with Image.open(src) as im:
        im.convert('RGB').resize((im.width * 2, im.height * 2), Image.BICUBIC).save(large, quality=95)
    r = Studio(cfg).run(large, tmp_path / 'out')
    assert r.status == 'done', r.reason
    steps = {s['step']: s['verdict'] for s in r.receipt['steps'] if 'verdict' in s}
    assert steps['crop'] == 'REFRAMED' and (steps['full_res'] == 'PASS') == full
    (w, h), (fw, fh) = Image.open(large).size, Image.open(r.final).size
    k = 1 if full else 1200 / max(w, h)
    assert r.final.endswith('final_full.jpg' if full else 'final.png')
    assert abs(fw - w * k * .85) <= .02 * w * k and abs(fh - h * k) <= .02 * h * k
