"""Read-only batch comparison with current and older receipts."""
import json
import subprocess
import sys

from conftest import ROOT

SCRIPT = ROOT / 'tools' / 'blindtest' / 'compare_runs.py'


def receipt(folder, name, data):
    path = folder / name
    path.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
    return path


def test_compare_pairs_and_reports_actual_draft_and_calls(tmp_path):
    a, b = tmp_path / 'A', tmp_path / 'B'
    a.mkdir()
    b.mkdir()
    files = [
        receipt(a, 'A_1_receipt.json', {
            'summary': {'g_draw': 2, 'label': '原片像素 + G 光色＋重构', 'reframed': True,
                        'redraw_reason': 'model:塔尖|顶端'},
            'steps': {'look': {'drafts': ['g.png', 'g.png'], 'g_used_index': 0}},
        }),
        receipt(b, 'B_01_receipt.json', {
            'verdict': 'DELIVER_LOOK (very dark original)',
            'steps': {'look': {'drafts': ['g1.png'], 'reframe': {'verdict': 'NO_REFRAME'}}},
        }),
        receipt(a, 'A_2_receipt.json', {
            'verdict': 'DELIVER_QUICK_N (G hard failure: clipping: new_black)',
            'summary': {'g_draw': 2, 'label': 'N 直出', 'reframed': False, 'redraw_reason': 'code:clipping'},
        }),
        receipt(b, 'B_2_receipt.json', {
            'verdict': 'DELIVER_G_DIRECT',
            'summary': {'g_draw': 2, 'label': 'G 直出 + 细节贴回', 'reframed': False},
        }),
        receipt(a, 'A_10_receipt.json', {'verdict': 'REDRAW_G: time_shift: day_to_sunset | NEXT: …',
                                       'summary': {'g_draw': 1}}),
    ]
    original = {path: path.read_bytes() for path in files}
    result = subprocess.run([sys.executable, str(SCRIPT), str(a), str(b)], capture_output=True, text=True, check=True)
    assert '| 1 | A | 1 | 原片像素 + G 光色＋重构 | 是 | model:塔尖\\|顶端 | 2 |' in result.stdout
    assert '| 2 | A | — | N 直出 | 否 | code:clipping | 2 |' in result.stdout
    assert '| 10 | B | 缺回执 |' in result.stdout
    assert 'code:time_shift: day_to_sunset' in result.stdout
    assert '| 第 2 稿比例 | 0/1 (0.0%) | 1/2 (50.0%) |' in result.stdout
    assert '| 发生补抽的比例 | 2/3 (66.7%) | 1/2 (50.0%) |' in result.stdout
    assert '| 平均每张 G 调用次数 | 1.67 (3 张) | 1.50 (2 张) |' in result.stdout
    assert '裁切决定一致率 1/2 (50.0%)' in result.stdout
    assert '路线一致率 1/2 (50.0%)' in result.stdout
    assert {path: path.read_bytes() for path in (*a.iterdir(), *b.iterdir())} == original


def test_compare_rejects_duplicate_photo_number(tmp_path):
    a, b = tmp_path / 'A', tmp_path / 'B'
    a.mkdir()
    b.mkdir()
    receipt(a, 'A_01_receipt.json', {})
    receipt(a, 'A_1_receipt.json', {})
    receipt(b, 'B_1_receipt.json', {})
    result = subprocess.run([sys.executable, str(SCRIPT), str(a), str(b)], capture_output=True, text=True)
    assert result.returncode == 2
    assert 'duplicate receipt number 1' in result.stderr


def test_compare_counts_recovered_first_draft_after_second_call(tmp_path):
    a, b = tmp_path / 'A', tmp_path / 'B'
    a.mkdir()
    b.mkdir()
    saved = {'verdict': 'DELIVER_LOOK (very dark original)', 'summary': {'g_draw': 2, 'reframed': False},
             'steps': {'look': {'drafts': ['first.png'], 'g_used_draw': 1}}}
    receipt(a, 'A_1_receipt.json', saved)
    receipt(b, 'B_1_receipt.json', saved)
    result = subprocess.run([sys.executable, str(SCRIPT), str(a), str(b)], capture_output=True, text=True, check=True)
    assert '| 1 | A | 1 | 原片像素 + G 光色 | 否 | — | 2 |' in result.stdout
