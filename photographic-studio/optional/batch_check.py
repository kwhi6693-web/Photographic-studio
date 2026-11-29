#!/usr/bin/env python3
"""Photographic Studio v1.6.5 - batch check: count the photos at the start of a batch, check every delivery at the end.
Usage (only when one message brings 2 or more photos):
  python3 batch_check.py start BATCH.json N ORIGINAL_1 ORIGINAL_2 ...
      N = how many photos the user's message holds (counted by the model); then the original files found in the
      sandbox, in the order they will be worked on. Reports COUNT_MISMATCH when N differs from the files given and
      MISSING_INPUT for a file that is not there or empty. Writes BATCH.json.
  python3 batch_check.py end BATCH.json RECEIPT_1 JPG_1 [RECEIPT_2 JPG_2 ...]
      one pair per photo, in the same order; "-" for a file that was not produced. Per photo:
        OK              delivered, the .jpg is on disk and not empty, the receipt summary is complete
        OK_WITH_GAPS    delivered, but summary.missing lists fields (or the receipt has no summary)
        NO_JPG          the receipt says delivered but the .jpg is missing or empty
        NOT_DELIVERED   a legitimate non-delivery (REDRAW_G not redrawn, STOP): say so to the user as it is
        NO_RECEIPT      no readable receipt
        SOURCE_MISMATCH the receipt was made from another original
        MISSING_INPUT   the original was not in the sandbox at the start
Report only: it never edits a photo, never retries, never asks for a retry; always exits 0 once it has run.
The model passes the "lines" on honestly before its final reply; a non-OK photo is explained, not hidden.
"""
import json, sys
from pathlib import Path

TOOL = 'batch_check.py v1.6.5'
TEXT = {
    'OK': '已交付',
    'OK_WITH_GAPS': '已交付，回执缺字段：{gaps}',
    'NO_JPG': '回执显示已交付，但成片 .jpg 不存在或是空文件',
    'NOT_DELIVERED': '未交付（{verdict}）——如实告诉用户，不必为凑齐而反复重试',
    'NO_RECEIPT': '没有可读的回执',
    'SOURCE_MISMATCH': '回执对应的原片是 {other}，不是这张',
    'MISSING_INPUT': '开始时沙盒里没有这张原片（或是空文件）',
}


def nonempty(path):
    return bool(path) and path != '-' and Path(path).is_file() and Path(path).stat().st_size > 0


def start(batch, expected, originals):
    photos = [{'index': i + 1, 'original': o, 'name': Path(o).name,
               'status': 'OK' if nonempty(o) else 'MISSING_INPUT'} for i, o in enumerate(originals)]
    problems = []
    if expected != len(originals):
        problems.append(f'COUNT_MISMATCH: 消息里 {expected} 张，读到 {len(originals)} 个原片文件')
    problems += [f"MISSING_INPUT: 第{p['index']}张 {p['name']}" for p in photos if p['status'] != 'OK']
    rec = {'tool': TOOL, 'step': 'start', 'expected': expected, 'found': len(originals), 'photos': photos,
           'verdict': 'OK' if not problems else 'CHECK: ' + '; '.join(problems),
           'next': [] if not problems else ['先告诉用户实际读到几张、缺哪张，再决定是否继续；不要假装收齐了']}
    Path(batch).write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding='utf-8')
    return rec


def check_one(photo, receipt_path, jpg):
    row = {'index': photo['index'], 'name': photo['name'], 'receipt': receipt_path, 'jpg': jpg}
    if photo.get('status') == 'MISSING_INPUT':
        row['status'] = 'MISSING_INPUT'
        return row
    try:
        receipt = json.loads(Path(receipt_path).read_text(encoding='utf-8'))
        assert isinstance(receipt, dict)
    except Exception:
        row['status'] = 'NO_RECEIPT'
        return row
    summary = receipt.get('summary')
    verdict = str(receipt.get('verdict') or '')
    row['verdict'] = verdict
    if isinstance(summary, dict):
        source = summary.get('source_file')
        if source and source != photo['name']:
            row.update(status='SOURCE_MISMATCH', other=source)
            return row
        delivered = summary.get('status') == 'DELIVER'
        gaps = list(summary.get('missing') or [])
        row['label'] = summary.get('label')
    else:
        delivered = verdict.startswith('DELIVER')
        gaps = ['summary']
    if not delivered:
        row['status'] = 'NOT_DELIVERED'
    elif not nonempty(jpg):
        row['status'] = 'NO_JPG'
    else:
        row['status'] = 'OK_WITH_GAPS' if gaps else 'OK'
    if gaps:
        row['gaps'] = gaps
    return row


def end(batch, files):
    rec = json.loads(Path(batch).read_text(encoding='utf-8'))
    photos = rec['photos']
    pairs = [files[i:i + 2] for i in range(0, len(files), 2)]
    notes = []
    if len(files) % 2:
        notes.append('参数不成对：每张照片要给“回执 成片.jpg”两项，没有的写 -')
    if len(pairs) != len(photos):
        notes.append(f'登记了 {len(photos)} 张，结束时给了 {len(pairs)} 组文件')
    rows = []
    for i, photo in enumerate(photos):
        receipt_path, jpg = (pairs[i] + ['-', '-'])[:2] if i < len(pairs) else ('-', '-')
        rows.append(check_one(photo, receipt_path, jpg))
    lines = []
    for r in rows:
        text = TEXT[r['status']].format(gaps='、'.join(r.get('gaps', [])), verdict=r.get('verdict', ''),
                                        other=r.get('other', ''))
        lines.append(f"第{r['index']}张 {r['name']}：{text}" + (f"（{r['label']}）" if r.get('label') else ''))
    if rec.get('expected') != rec.get('found'):
        notes.append(f"开始时消息里 {rec.get('expected')} 张，只读到 {rec.get('found')} 个原片文件")
    bad = [r for r in rows if r['status'] != 'OK']
    out = {'tool': TOOL, 'step': 'end', 'photos': rows, 'lines': lines, 'notes': notes,
           'counts': {s: sum(r['status'] == s for r in rows) for s in TEXT if any(r['status'] == s for r in rows)},
           'verdict': 'ALL_OK' if not bad and not notes else 'CHECK',
           'next': [] if not bad and not notes else
           ['把 lines 和 notes 如实告诉用户；NO_JPG 先补出 .jpg 链接；NOT_DELIVERED、MISSING_INPUT 照实说明即可，不要求重试']}
    rec['end'] = out
    Path(batch).write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding='utf-8')
    return out


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    if len(a) >= 3 and a[0] == 'start':
        try:
            expected = int(a[2])
        except ValueError:
            sys.exit('batch_check.py start: N must be a whole number\n' + __doc__)
        rec = start(a[1], expected, a[3:])
    elif len(a) >= 2 and a[0] == 'end':
        if not Path(a[1]).is_file():
            sys.exit(f'batch_check.py end: {a[1]} not found - run "start" first')
        rec = end(a[1], a[2:])
    else:
        sys.exit(__doc__)
    print(json.dumps(rec, ensure_ascii=False, indent=1))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
