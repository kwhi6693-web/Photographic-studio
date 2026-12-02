#!/usr/bin/env python3
"""Photographic Studio blind test - score one run against its answer key.

Usage:
  python3 tools/blindtest/score.py --run RUN_DIR --answers answers.txt [more.txt ...]
  (answers may also be piped on stdin; lines that are not answers are ignored)

Answer lines are what the page prints, e.g.
  1-03 2 明显 都能发 清透
  1-04 1 略好 不想发 -
  1-05 平 一致
Legacy lines omit the strength field.

Gate rules are taken from key.json. Both answers must agree for a photo win.
Exit code: 0 gate passed, 1 gate failed, 2 incomplete (missing answers or a voided batch).
"""
import argparse, json, os, re, sys
from pathlib import Path

USABILITY = r'两张都能发|都能发|差的这张不想发|不想发'
LINE = re.compile(
    rf'^\s*(\d+)-(\d+)\s+(1|2|平)(?:\s+(?:(略好|明显)\s+)?({USABILITY}))?(?:\s+(.*?))?\s*$'
)
LEGACY_LINE = re.compile(
    rf'^\s*(\d+)-(\d+)\s+(1|2|平)(?:\s+({USABILITY}))?(?:\s+(.*?))?\s*$'
)
STRENGTH = {'未标': 0, '略好': 1, '明显': 2}
VETO_LABELS = {1: '单题不想发', 2: '同 G 稿下两题均选基准', 3: '明显输', 4: '至少三张受保护照片全部基准胜'}


def parse(text, *, legacy=False):
    pattern = LEGACY_LINE if legacy else LINE
    out = {}
    for raw in text.splitlines():
        m = pattern.match(raw)
        if not m:
            continue
        if legacy:
            b, k, choice, flag, word = m.groups()
            strength = None
        else:
            b, k, choice, strength, flag, word = m.groups()
        qid = f'{int(b)}-{int(k):02d}'
        usable = None if flag is None else (flag in ('都能发', '两张都能发'))
        out[qid] = {'choice': choice, 'usable': usable, 'word': (word or '').strip(' -') or None,
                    'strength': strength or '未标'}
    return out


def score(key, answers):
    cand, base = key['candidate'], key['baseline']
    protected_intents = key.get('protected', {})
    g_draft = key.get('g_draft')
    gate_mode = key.get('gate', 'normal')
    batches, photos = [], {}
    for b in key['batches']:
        qs = b['questions']
        got = [q for q in qs if q['q'] in answers]
        st = {'batch': b['batch'], 'photos': b['photos'], 'answered': len(got), 'questions': len(qs)}
        if not got:
            st['status'] = 'not answered'
        elif len(got) < len(qs):
            st['status'] = 'incomplete'
            st['missing'] = [q['q'] for q in qs if q['q'] not in answers]
        else:
            bad = [q['q'] for q in qs if q['kind'] == 'sentinel' and answers[q['q']]['choice'] != '平']
            st['status'] = 'void' if bad else 'valid'
            if bad:
                st['failed_sentinels'] = bad
        batches.append(st)
        if st['status'] != 'valid':
            continue
        for q in qs:
            if q['kind'] != 'pair':
                continue
            a = answers[q['q']]
            winner = None if a['choice'] == '平' else (q['img1'] if a['choice'] == '1' else q['img2'])
            p = photos.setdefault(q['photo'], {'answers': [], 'words': []})
            p['answers'].append({'q': q['q'], 'winner': winner, 'usable': a['usable'],
                                 'strength': a.get('strength', '未标')})
            if a['word']:
                p['words'].append(a['word'])

    wins_c = wins_b = ties = 0
    regressions, vetoes, flags, leans = [], [], [], []
    protected, normal = {}, {}
    for pid, p in sorted(photos.items()):
        w = [x['winner'] for x in p['answers']]
        not_ok = any(x['usable'] is False for x in p['answers'])
        if w[0] is not None and w[0] == w[1]:
            p['verdict'] = 'candidate' if w[0] == cand else 'baseline'
        elif None not in w:
            p['verdict'] = 'tie (split)'      # each answer picked a different version
        else:
            p['verdict'] = 'tie'
        p['not_fine_to_post'] = not_ok
        if p['verdict'] in ('candidate', 'baseline'):
            p['strength'] = max((a['strength'] for a in p['answers']), key=STRENGTH.get)
        elif w.count(None) == 1:
            leans.append({'photo': pid, 'towards': 'candidate' if cand in w else 'baseline'})
        if pid in protected_intents:
            p['intent'] = protected_intents[pid]
            protected[pid] = p
            rules = []
            if any(a['winner'] == base and a['usable'] is False for a in p['answers']):
                rules.append(1)
            if p['verdict'] == 'baseline':
                if g_draft == 'same':
                    rules.append(2)
                elif g_draft == 'new':
                    if p['strength'] == '明显':
                        rules.append(3)
                    elif all(a['strength'] == '略好' for a in p['answers']):
                        flags.append({'photo': pid, 'reason': '略输'})
            if rules:
                vetoes.append({'photo': pid, 'rules': rules})
            continue

        normal[pid] = p
        if p['verdict'] == 'candidate':
            wins_c += 1
        elif p['verdict'] == 'baseline':
            wins_b += 1
            if not_ok:
                p['regression'] = True
                regressions.append(pid)
        else:
            ties += 1

    complete = all(b['status'] == 'valid' for b in batches)
    # The sweep requires results for every protected photo, even across batches.
    if (g_draft == 'new' and len(protected_intents) >= 3 and protected.keys() == protected_intents.keys()
            and all(p['verdict'] == 'baseline' for p in protected.values())):
        vetoes.append({'photo': None, 'photos': list(protected), 'rules': [4]})

    reasons = []
    if not complete:
        reasons.append('有批次未答完或已作废')
    if regressions:
        reasons.append('倒退：' + '、'.join(regressions))
    for veto in vetoes:
        labels = '、'.join(VETO_LABELS[rule] for rule in veto['rules'])
        ids = veto['photo'] or '、'.join(veto['photos'])
        reasons.append(f'{ids} 受保护照片：{labels}')
    if gate_mode == 'parity':
        if wins_c < wins_b:
            reasons.append(f'候选胜少于基准胜（候选 {wins_c} : 基准 {wins_b}）')
    elif wins_c <= wins_b:
        reasons.append(f'没有净胜（候选 {wins_c} : 基准 {wins_b}）')
    gate = 'incomplete' if not complete else ('pass' if not reasons else 'fail')
    return {'candidate': cand, 'baseline': base, 'mode': key.get('mode'), 'batches': batches, 'photos': photos,
            'totals': {'candidate_wins': wins_c, 'baseline_wins': wins_b, 'ties': ties},
            'protected': protected, 'normal': normal, 'vetoes': vetoes, 'flags': flags, 'leans': leans,
            'g_draft': g_draft, 'gate_mode': gate_mode, 'set': key.get('set'), 'holdout_run': key.get('holdout_run'),
            'regressions': regressions, 'gate': gate, 'reasons': reasons}


VERDICT_ZH = {'candidate': '候选胜', 'baseline': '基准胜', 'tie': '平', 'tie (split)': '平（两次不一致）'}
STATUS_ZH = {'valid': '有效', 'void': '作废（哨兵未过）', 'incomplete': '未答完', 'not answered': '未作答'}


def report(r, *, color=False):
    gate = {'pass': '通过', 'fail': '未通过', 'incomplete': '未完成'}[r['gate']]
    flagged = {item['photo'] for item in r['flags']}
    veto_labels = {}
    for veto in r['vetoes']:
        ids = [veto['photo']] if veto['photo'] is not None else veto['photos']
        for pid in ids:
            veto_labels.setdefault(pid, []).extend(VETO_LABELS[rule] for rule in veto['rules'])
    summary = []
    if veto_labels:
        summary.append(f"{len(veto_labels)} 张受保护照片触发否决（{'、'.join(sorted(veto_labels))}）")
    if flagged:
        summary.append(f'{len(flagged)} 项警告（{"、".join(sorted(flagged))}）')
    if r['regressions']:
        summary.append(f"{len(r['regressions'])} 项常规照片倒退")
    if not summary and r['reasons']:
        summary.append(r['reasons'][0])
    conclusion = f'结论：{gate}' + (' — ' + '，'.join(summary) if summary else '')

    gate_mode = 'parity（只要求不比旧版差）' if r['gate_mode'] == 'parity' else 'normal'
    holdout = f"，验收照片第 {r['holdout_run']} 次" if r['set'] == 'holdout' else ''
    details = f"{r['mode']} 模式，G 稿：{r['g_draft'] or '未知'}，门槛：{gate_mode}{holdout}"
    lines = [conclusion, '', f"候选 {r['candidate']}  对  基准 {r['baseline']}（{details}）", '']
    for b in r['batches']:
        extra = ''
        if b.get('failed_sentinels'):
            extra = '，未过哨兵：' + ', '.join(b['failed_sentinels'])
        if b.get('missing'):
            extra = '，缺：' + ', '.join(b['missing'])
        lines.append(f"第 {b['batch']} 批：{STATUS_ZH[b['status']]}（{b['answered']}/{b['questions']} 题{extra}）")
    for heading, section in (('受保护照片', r['protected']), ('常规照片', r['normal'])):
        lines.extend(['', heading])
        for pid, p in section.items():
            verdict = VERDICT_ZH[p['verdict']]
            if p.get('strength', '未标') != '未标':
                verdict += '·' + p['strength']
            details = [f'{pid:8s} {verdict}']
            if pid in veto_labels:
                details.append('← 否决（' + '、'.join(veto_labels[pid]) + '）')
            if pid in flagged:
                warning = '← 警告：略输'
                details.append(f'\x1b[31m{warning}\x1b[0m' if color else warning)
            if p.get('regression'):
                details.append('← 倒退')
            elif p['not_fine_to_post'] and pid not in veto_labels:
                details.append('（有「不想发」）')
            if 'intent' in p:
                details.append('意图：' + p['intent'])
            if p['words']:
                details.append('备注：' + '、'.join(p['words']))
            lines.append('   '.join(details))

    t = r['totals']
    lines += ['', f"合计（常规）：候选胜 {t['candidate_wins']}，基准胜 {t['baseline_wins']}，平 {t['ties']}"]
    if r['leans']:
        signals = [f"{item['photo']} 偏向{'候选' if item['towards'] == 'candidate' else '基准'}"
                   for item in r['leans']]
        lines += ['', '偏向信号（只看不计分）：' + '、'.join(signals), '']
    lines.append(f'合并门槛：{gate}' + ('（' + '；'.join(r['reasons']) + '）' if r['reasons'] else ''))
    return '\n'.join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--run', required=True)
    ap.add_argument('--answers', nargs='*', default=[])
    a = ap.parse_args(argv)
    run = Path(a.run)
    key = json.loads((run / 'key.json').read_text(encoding='utf-8'))
    text = '\n'.join(Path(f).read_text(encoding='utf-8') for f in a.answers) if a.answers else sys.stdin.read()
    r = score(key, parse(text, legacy='g_draft' not in key))
    (run / 'result.json').write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding='utf-8')
    print(report(r, color=sys.stdout.isatty() and not os.environ.get('NO_COLOR')))
    return {'pass': 0, 'fail': 1, 'incomplete': 2}[r['gate']]


if __name__ == '__main__':
    sys.exit(main())
