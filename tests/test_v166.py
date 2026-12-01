"""Night transfer, unchanged daylight pixels and crop limits through the production look route."""
import hashlib
import json
import shutil
import sys

from PIL import Image
import pytest

import look_route
import pipeline
from test_v165 import real_g, run_pipeline


@pytest.mark.parametrize('case,genre,why', [
    ('b1_01', None, 'very_dark'),
    ('b1_01', 'night', 'both'),
    ('b1_05', 'night', 'genre=night'),
    ('b1_05', 'museum', None),
])
def test_transfer_switch_and_receipt(tmp_path, monkeypatch, case, genre, why):
    source, draft, params = real_g(case)
    out, receipt = tmp_path / 'out.png', tmp_path / 'receipt.json'
    options = ['--g-direct', '--g-draw=1']
    if genre:
        options.append(f'--genre={genre}')
    if why == 'genre=night':
        # An ordinary bright original goes straight to look when its keep box is large.
        params = tmp_path / 'params.json'
        params.write_text(json.dumps({'keep': [{'box': [0, 0, .8, .8]}]}))
    flags = []
    real_tool = look_route.tool

    def record_tool(name, *args):
        if name == 'look_transfer.py':
            flags.append('--night' in args)
        return real_tool(name, *args)

    monkeypatch.setattr(look_route, 'tool', record_tool)
    monkeypatch.setattr(sys, 'argv', ['pipeline.py', *map(str, (source, draft, params, out, receipt)), *options])
    assert pipeline.main() == 0
    result = json.loads(receipt.read_text())
    assert result['verdict'].startswith('DELIVER_LOOK')
    assert flags == [why is not None]
    assert result['steps']['look']['night_mode'] == {'on': why is not None, 'why': why}
    if why is None:
        assert result['verdict'] == 'DELIVER_LOOK (G hard failure: museum without keep)'
        # SHA-256 of decoded b1_05 RGB bytes produced by 88f6664 on each pinned CI backend.
        expected = {'opencv': '26123fd25ec9ce5fe92f2d92d855ffa842ff810f3b69994eb73ce69c5d374134',
                    'cvlite': 'ae8217ad32c9f822757b73cc5cf3a8ccf997746e7f3020fbddd636c563d40ae5'}
        assert hashlib.sha256(Image.open(out).convert('RGB').tobytes()).hexdigest() == expected[result['backend']]


@pytest.mark.parametrize('flag,verdict', [('--g-direct', 'DELIVER_G_DIRECT'), ('--quick-n', 'DELIVER_QUICK_N')])
def test_other_routes_omit_night_mode(tmp_path, flag, verdict):
    source, draft, params = real_g('b1_05')
    result = run_pipeline(source, draft, params, tmp_path / 'out.png', tmp_path / 'r.json', flag, '--genre=night')
    assert result['verdict'] == verdict
    assert 'night_mode' not in json.dumps(result)


@pytest.mark.parametrize('width,share,accepted', [(2000, .6, False), (2000, .8, True),
                                                    (1200, .8, False), (2000, .75, True), (1250, .8, True)])
def test_crop_limits(tmp_path, monkeypatch, width, share, accepted):
    source, out = tmp_path / 'original.png', tmp_path / 'out.png'
    Image.new('RGB', (width, 240), (100, 110, 120)).save(source)
    real_tool = look_route.tool

    def identity_transfer(name, *args):
        if name == 'look_transfer.py':
            shutil.copyfile(source, args[2])
            return {'verdict': 'DONE'}
        return real_tool(name, *args)

    monkeypatch.setattr(look_route, 'tool', identity_transfer)
    params = {'reframe': {'box': [0, 0, share, 1], 'allow_aspect_change': True}}
    steps = look_route.run(source, [source], params, out, 'crop test')
    frame = steps['reframe']
    assert frame['area_retained'] == share
    assert frame['verdict'] == ('REFRAMED' if accepted else 'SKIPPED_TOO_TIGHT: delivered uncropped')
    assert Image.open(out).size == (round(width * share) if accepted else width, 240)
