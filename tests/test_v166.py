"""Night transfer, unchanged daylight pixels and crop limits through the production look route."""
import json
import shutil
import sys

from PIL import Image
import pytest

import look_finish
import look_route
import pipeline
from ps_common import load_rgb, save_png
from test_v165 import real_g, run_pipeline


def render_uncropped_look(tool, source, draft, folder):
    """The look steps for one draft without reframing: day transfer, finish, highlight trim."""
    looked = folder / 'legacy-look.png'
    report = tool('look_transfer.py', source, draft, looked, folder / 'legacy-look.json')
    assert str(report.get('verdict', '')).startswith('DONE') and looked.exists(), report

    floored, _ = look_finish.finish(load_rgb(source), load_rgb(draft), load_rgb(looked))
    current = folder / 'legacy-floored.png'
    save_png(floored, current)
    trimmed = folder / 'legacy-trimmed.png'
    trim = tool('n_trim.py', current, trimmed)
    if str(trim.get('verdict', '')).startswith('PASS') and trimmed.exists():
        current = trimmed

    output = folder / 'legacy.png'
    save_png(load_rgb(current), output)
    return output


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
    # a draft that look_transfer.py can use but align_g cannot: the only photos still finished by the transfer alone
    monkeypatch.setattr(look_route, 'align_g', lambda *_: (None, {}))
    monkeypatch.setattr(sys, 'argv', ['pipeline.py', *map(str, (source, draft, params, out, receipt)), *options])
    assert pipeline.main() == 0
    result = json.loads(receipt.read_text())
    assert result['verdict'].startswith('DELIVER_LOOK')
    assert flags == [why is not None]
    assert result['steps']['look']['night_mode'] == {'on': why is not None, 'why': why}
    if why is None:
        assert result['verdict'] == 'DELIVER_LOOK (G hard failure: museum without keep)'
        assert not pipeline.reframe_args(json.loads(params.read_text()).get('reframe') or {})
        expected = render_uncropped_look(real_tool, source, draft, tmp_path)
        with Image.open(out) as actual_image, Image.open(expected) as expected_image:
            assert actual_image.size == expected_image.size
            assert actual_image.convert('RGB').tobytes() == expected_image.convert('RGB').tobytes()


@pytest.mark.parametrize('flag,verdict,night', [('--g-direct', 'DELIVER_LOOK (main route)', True), ('--quick-n', 'DELIVER_QUICK_N', False)])
def test_only_the_look_route_transfers(tmp_path, flag, verdict, night):
    source, draft, params = real_g('b1_05')
    result = run_pipeline(source, draft, params, tmp_path / 'out.png', tmp_path / 'r.json', flag, '--genre=night')
    assert result['verdict'] == verdict
    assert ('night_mode' in json.dumps(result)) is night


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
