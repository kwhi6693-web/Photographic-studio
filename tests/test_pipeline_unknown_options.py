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


def test_valid_options_between_positionals_with_equals_in_path(tmp_path, monkeypatch):
    """Review round 1 (Codex): options interleaved with positionals, a --g-prev path containing '=',
    and an explicit receipt path must parse exactly as before (no unknown options, receipt where asked)."""
    monkeypatch.chdir(tmp_path)
    pixels = synth.day()
    source = synth.save(pixels, tmp_path / 'source.png')
    draft = synth.save(synth.good_edit(pixels), tmp_path / 'draft.png')
    previous = synth.save(synth.good_edit(pixels), tmp_path / 'g1=first.png')
    out, receipt = tmp_path / 'final.png', tmp_path / 'receipt.json'
    result = run_tool('pipeline.py', source, '--g-direct', draft, '--g-draw=2', 'params.json',
                      f'--g-prev={previous}', out, '--redraw-reason=code:test', receipt)
    assert result.returncode == 0, result.stderr
    stdout = json.loads(result.stdout)
    assert json.loads(receipt.read_text(encoding='utf-8')) == stdout
    assert stdout['summary']['unknown_options'] == []
    assert stdout['summary']['g_draw'] == 2
    assert '未识别' not in result.stderr
    assert sorted(p.name for p in tmp_path.iterdir() if p.is_file()) == sorted(
        ['source.png', 'draft.png', 'g1=first.png', 'final.png', 'receipt.json'])
