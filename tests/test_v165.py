"""v1.6.5 run reliability: the receipt summary (added, never changing pixels or existing fields) and batch_check.py."""
import json

import pytest

import g_first
from conftest import ROOT, load, run_tool

FIXTURES = ROOT / 'tests' / 'fixtures'
OLD_TOP = {'tool', 'backend', 'steps', 'next', 'output', 'verdict'}
SUMMARY = {'skill_version', 'commit', 'mode', 'source_file', 'source_size', 'output_size', 'output_exists', 'g_draw',
           'status', 'label', 'reframed', 'missing', 'unknown_options'}


def real_g(name):
    folder = FIXTURES / 'real_g' / name
    return next(folder.glob('original.*')), folder / 'g.png', folder / 'params.json'


def run_pipeline(*args):
    process = run_tool('pipeline.py', *args)
    assert process.returncode == 0, process.stderr[-1500:]
    return json.loads(process.stdout)


def size(path):
    return list(reversed(load(path).shape[:2]))


def test_g_direct_summary_is_complete_and_true(tmp_path):
    source, generated, params = real_g('b1_05')
    out, receipt = tmp_path / 'o.png', tmp_path / 'r.json'
    result = run_pipeline(source, generated, params, out, receipt, '--g-direct', '--g-draw=1')
    assert json.loads(receipt.read_text()) == result
    assert OLD_TOP <= set(result) and set(result) - OLD_TOP == {'summary'}
    s = result['summary']
    assert set(s) == SUMMARY
    assert s['unknown_options'] == []
    assert s['skill_version'] == 'v1.6.8' and s['mode'] == 'g-direct' and s['g_draw'] == 1
    assert s['status'] == 'DELIVER' and s['label'].startswith('原片像素 + G 光色')
    assert s['source_file'] == source.name and s['source_size'] == size(source)
    assert s['output_exists'] and s['output_size'] == size(out)
    assert s['missing'] == []


def test_g_draw_not_given_is_null_and_listed_never_guessed(tmp_path):
    source, generated, params = real_g('b1_05')
    s = run_pipeline(source, generated, params, tmp_path / 'o.png', tmp_path / 'r.json', '--g-direct')['summary']
    assert s['g_draw'] is None and s['missing'] == ['g_draw']


def test_quick_n_summary(tmp_path):
    source, _, _ = real_g('b1_02')
    params = tmp_path / 'p.json'
    params.write_text('{}')
    s = run_pipeline(source, source, params, tmp_path / 'q.png', tmp_path / 'q.json', '--quick-n')['summary']
    assert s['mode'] == 'quick-n' and s['label'] == 'N 直出' and s['missing'] == []


def test_look_route_summary(tmp_path):
    source, generated, params = real_g('b1_02')          # very dark: draw 1 goes straight to the look route
    result = run_pipeline(source, generated, params, tmp_path / 'o.png', tmp_path / 'r.json', '--g-direct', '--g-draw=1')
    assert result['verdict'].startswith('DELIVER_LOOK')
    assert result['summary']['label'].startswith('原片像素 + G 光色')


def test_redraw_summary_has_no_output_and_no_label(tmp_path, monkeypatch):
    import pipeline
    source, generated, params = real_g('b1_05')
    monkeypatch.setattr(g_first, 'run', lambda *a, **k: {
        'verdict': 'REDRAW_G: precheck: scene correspondence', 'next': [g_first.REDRAW_HINTS['scene correspondence']],
        'steps': {'g_first': {'mode': 'g-direct'}}, 'output': None})
    receipt = tmp_path / 'r.json'
    monkeypatch.setattr('sys.argv', ['pipeline.py', str(source), str(generated), str(params),
                                     str(tmp_path / 'o.png'), str(receipt), '--g-direct', '--g-draw=1'])
    assert pipeline.main() == 0
    s = json.loads(receipt.read_text())['summary']
    assert s['status'] == 'REDRAW_G' and s['label'] is None and not s['output_exists'] and s['missing'] == []


def test_summary_does_not_change_pixels(tmp_path):
    """The summary is written after the image work: two runs, with and without --g-draw, give the same bytes."""
    source, generated, params = real_g('b1_05')
    run_pipeline(source, generated, params, tmp_path / 'a.png', tmp_path / 'a.json', '--g-direct', '--g-draw=1')
    run_pipeline(source, generated, params, tmp_path / 'b.png', tmp_path / 'b.json', '--g-direct')
    assert (tmp_path / 'a.png').read_bytes() == (tmp_path / 'b.png').read_bytes()


# batch_check.py

def batch(*args):
    process = run_tool('batch_check.py', *args)
    assert process.returncode == 0, process.stderr[-800:]
    return json.loads(process.stdout)


def receipt(path, source, status='DELIVER', missing=(), verdict=None):
    verdict = verdict or {'DELIVER': 'DELIVER_G_DIRECT', 'REDRAW_G': 'REDRAW_G: precheck', 'STOP': 'STOP: x'}[status]
    path.write_text(json.dumps({'verdict': verdict, 'summary': {
        'source_file': source.name, 'status': status, 'missing': list(missing),
        'label': 'G 直出 + 细节贴回' if status == 'DELIVER' else None}}))
    return path


@pytest.fixture
def photos(tmp_path):
    files = []
    for i in range(1, 6):
        p = tmp_path / f'IMG_{i}.jpg'
        p.write_bytes(b'x')
        files.append(p)
    return files


def test_start_counts_and_finds_missing_inputs(tmp_path, photos):
    ok = batch('start', tmp_path / 'b.json', 3, *photos[:3])
    assert ok['verdict'] == 'OK' and ok['found'] == 3
    short = batch('start', tmp_path / 'c.json', 4, *photos[:3])
    assert 'COUNT_MISMATCH' in short['verdict'] and short['next']
    photos[1].write_bytes(b'')
    empty = batch('start', tmp_path / 'd.json', 3, *photos[:3], )
    assert 'MISSING_INPUT' in empty['verdict'] and empty['photos'][1]['status'] == 'MISSING_INPUT'


def test_end_labels_every_case_without_demanding_retries(tmp_path, photos):
    b = tmp_path / 'b.json'
    batch('start', b, 5, *photos)
    jpg = tmp_path / 'final.jpg'
    jpg.write_bytes(b'jpeg')
    empty_jpg = tmp_path / 'empty.jpg'
    empty_jpg.write_bytes(b'')
    pairs = [
        receipt(tmp_path / 'r1.json', photos[0]), jpg,                                  # OK
        receipt(tmp_path / 'r2.json', photos[1], missing=['g_draw']), jpg,              # OK_WITH_GAPS
        receipt(tmp_path / 'r3.json', photos[2]), empty_jpg,                            # NO_JPG
        receipt(tmp_path / 'r4.json', photos[3], status='REDRAW_G'), '-',              # NOT_DELIVERED
        receipt(tmp_path / 'r5.json', photos[0]), jpg,                                  # SOURCE_MISMATCH
    ]
    out = batch('end', b, *pairs)
    assert [r['status'] for r in out['photos']] == ['OK', 'OK_WITH_GAPS', 'NO_JPG', 'NOT_DELIVERED', 'SOURCE_MISMATCH']
    assert out['verdict'] == 'CHECK' and len(out['lines']) == 5
    assert '不必为凑齐而反复重试' in out['lines'][3]
    assert json.loads(b.read_text())['end'] == out


def test_end_missing_receipt_input_and_old_receipts(tmp_path, photos):
    b = tmp_path / 'b.json'
    photos[2].unlink()
    batch('start', b, 3, *photos[:3])
    jpg = tmp_path / 'f.jpg'
    jpg.write_bytes(b'j')
    old = tmp_path / 'old.json'
    old.write_text(json.dumps({'verdict': 'DELIVER_G_DIRECT'}))            # a receipt from before v1.6.5
    out = batch('end', b, old, jpg, tmp_path / 'nope.json', '-')        # third pair not given
    assert [r['status'] for r in out['photos']] == ['OK_WITH_GAPS', 'NO_RECEIPT', 'MISSING_INPUT']
    assert out['photos'][0]['gaps'] == ['summary'] and out['notes']


def test_end_all_ok(tmp_path, photos):
    b = tmp_path / 'b.json'
    batch('start', b, 2, *photos[:2])
    jpg = tmp_path / 'f.jpg'
    jpg.write_bytes(b'j')
    out = batch('end', b, receipt(tmp_path / 'a.json', photos[0]), jpg, receipt(tmp_path / 'c.json', photos[1]), jpg)
    assert out['verdict'] == 'ALL_OK' and out['next'] == [] and out['counts'] == {'OK': 2}


def test_end_before_start_is_a_clear_error(tmp_path):
    process = run_tool('batch_check.py', 'end', tmp_path / 'none.json')
    assert process.returncode != 0 and 'start' in process.stderr
