#!/usr/bin/env python3
"""Compare two receipt directories by photo number (read-only)."""
import argparse
import json
import re
from pathlib import Path

RECEIPT_NAME = re.compile(r'(?:.+_)?([0-9]+)_receipt\.json')
ROUTES = {
    'DELIVER_G_DIRECT': 'G 直出 + 细节贴回',
    'DELIVER_LOOK': '原片像素 + G 光色',
    'DELIVER_QUICK_N': 'N 直出',
}


def read_batch(folder):
    if not folder.is_dir():
        raise ValueError(f'{folder}: expected a receipt directory')
    batch = {}
    for path in sorted(folder.glob('*_receipt.json')):
        match = RECEIPT_NAME.fullmatch(path.name)
        if not match:
            raise ValueError(f'{path}: expected a numbered receipt filename')
        number = int(match[1])
        if number in batch:
            raise ValueError(f'{path}: duplicate receipt number {number}')
        rec = json.loads(path.read_text(encoding='utf-8-sig'))
        if not isinstance(rec, dict):
            raise ValueError(f'{path}: expected a receipt object')
        batch[number] = receipt_row(rec)
    if not batch:
        raise ValueError(f'{folder}: no numbered receipts found')
    return batch


def receipt_row(rec):
    summary = rec.get('summary') or {}
    steps = rec.get('steps') or {}
    first = steps.get('g_first') or {}
    look = steps.get('look') or {}
    verdict = str(rec.get('verdict') or '')
    label = summary.get('label')
    route = next((name for prefix, name in ROUTES.items() if verdict.startswith(prefix)), None)
    if label:
        route = label.removesuffix('＋重构')
    elif verdict.startswith('DELIVER | G_FIRST_DEGRADED:'):
        route = ROUTES['DELIVER_G_DIRECT']
    frames = [steps.get('reframe')] + [step.get('reframe') for step in (first, look, steps.get('quick_n') or {})]
    reframed = summary.get('reframed')
    if reframed is None and route and any(isinstance(frame, dict) for frame in frames):
        reframed = any(isinstance(frame, dict) and frame.get('verdict') == 'REFRAMED' for frame in frames)
    draw = summary.get('g_draw') or first.get('g_draw')
    calls = draw if draw in (1, 2) else None
    if summary.get('mode') == 'quick-n' or 'G hard failure: no G' in verdict:
        calls = 0
    if calls is None and look.get('drafts') and verdict.startswith('DELIVER_LOOK (') and not first:
        calls = 1  # Straight-to-look on draw 1, even if the CLI omitted --g-draw.
    selected = calls if route in (ROUTES['DELIVER_G_DIRECT'], ROUTES['DELIVER_LOOK']) else None
    if selected == 2 and route == ROUTES['DELIVER_LOOK']:
        drafts = look.get('drafts') or []
        index = look.get('g_used_index')
        used_draw = look.get('g_used_draw')
        if used_draw in (1, 2):
            selected = used_draw
        elif len(drafts) == 2:
            if index not in (0, 1):
                used = look.get('g_used')
                index = drafts.index(used) if drafts.count(used) == 1 else None
            selected = index + 1 if index is not None else None
    reason = summary.get('redraw_reason')
    if not reason and verdict.startswith('REDRAW_G: '):
        reason = 'code:' + verdict.removeprefix('REDRAW_G: ').split(' | NEXT: ', 1)[0]
    if not label and route:
        label = route + ('＋重构' if reframed else '')
    return {'稿次': selected, '成片标签': label, '裁切': reframed, '重画原因': reason,
            'G 调用': calls, '路线': route}


def ratio(top, bottom):
    return f'{top}/{bottom} ({top / bottom:.1%})' if bottom else '—'


def batch_metrics(batch):
    calls = [row['G 调用'] for row in batch.values() if row['G 调用'] is not None]
    selected = [row['稿次'] for row in batch.values() if row['稿次'] is not None]
    return (ratio(selected.count(2), len(selected)), ratio(calls.count(2), len(calls)),
            f'{sum(calls) / len(calls):.2f} ({len(calls)} 张)' if calls else '—')


def agreement(pairs, field):
    known = [(a[field], b[field]) for a, b in pairs if a[field] is not None and b[field] is not None]
    return ratio(sum(a == b for a, b in known), len(known))


def display(value):
    if value is None:
        return '—'
    if isinstance(value, bool):
        return '是' if value else '否'
    return str(value).replace('|', r'\|').replace('\n', ' ').replace('\r', ' ')


def compare(a, b):
    print('| 编号 | 批次 | 使用稿次 | 成片标签 | 裁切 | 重画原因 | G 调用 |')
    print('| --- | --- | --- | --- | --- | --- | --- |')
    fields = ('稿次', '成片标签', '裁切', '重画原因', 'G 调用')
    for number in sorted(a.keys() | b.keys()):
        for label, batch in (('A', a), ('B', b)):
            row = batch.get(number)
            cells = [display(row[field]) for field in fields] if row else ['缺回执'] + ['—'] * 4
            print('| ' + ' | '.join([str(number), label, *cells]) + ' |')
    print('\n| 汇总 | A | B |\n| --- | --- | --- |')
    for metric, av, bv in zip(('第 2 稿比例', '发生补抽的比例', '平均每张 G 调用次数'), batch_metrics(a), batch_metrics(b)):
        print(f'| {metric} | {av} | {bv} |')
    pairs = [(a[number], b[number]) for number in sorted(a.keys() & b.keys())]
    print(f'\n配对 {len(pairs)} 张。缺失或无法确认的值不计入相应比例。')
    print(f"- 裁切决定一致率 {agreement(pairs, '裁切')}")
    print(f"- 路线一致率 {agreement(pairs, '路线')}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('run_a', type=Path)
    parser.add_argument('run_b', type=Path)
    args = parser.parse_args()
    try:
        a, b = read_batch(args.run_a), read_batch(args.run_b)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    compare(a, b)


if __name__ == '__main__':
    main()
