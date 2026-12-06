"""Exercise the packaged CLI, including receipt-path parsing and both delivery routes."""
import json

import pytest

import synth
from conftest import run_tool


@pytest.mark.parametrize('route, unknown', [
    ('--g-direct', []),
    ('--g-direct', ['--g-drict']),
    ('--g-direct', ['--g-direct=1']),
    ('--g-direct', ['--g-darw=2']),
    ('--g-direct', ['--g-draw', '2']),
    ('--quick-n', ['--g-drict']),
])
def test_unknown_options(tmp_path, monkeypatch, route, unknown):
    monkeypatch.chdir(tmp_path)
    pixels = synth.day()
    source = synth.save(pixels, tmp_path / 'source.png')
    draft = synth.save(synth.good_edit(pixels), tmp_path / 'draft.png')
    out = tmp_path / 'final.png'
    options = [route]
    if not unknown:
        options += ['--no-g', '--genre=day', '--g-draw=2', f'--g-prev={draft}',
                    '--redraw-reason=code:test', '--ghost-residual-limit=0.02']
    result = run_tool('pipeline.py', source, draft, 'params.json', out, *options, *unknown)
    assert result.returncode == 0, result.stderr
    assert out.is_file()
    receipt = json.loads(result.stdout)
    assert receipt['summary']['unknown_options'] == unknown
    warnings = [line for line in result.stderr.splitlines() if '未识别' in line]
    assert warnings == (['pipeline.py: 未识别的参数已忽略（照常处理）：' + ', '.join(unknown)] if unknown else [])
    assert not (tmp_path / '2').exists()
