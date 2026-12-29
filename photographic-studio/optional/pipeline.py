#!/usr/bin/env python3
"""Photographic Studio v1.6.9 - pipeline: everything after the G call, in one command.
Usage: python3 pipeline.py SOURCE G_OUTPUT PARAMS_JSON OUT_PNG [RECEIPT_JSON] --g-direct [--g-draw=2 --g-prev=G1 --redraw-reason=code:REASON] [--genre=museum|night]
       python3 pipeline.py SOURCE SOURCE PARAMS_JSON OUT_PNG [RECEIPT_JSON] --quick-n
  SOURCE      the original photo;  G_OUTPUT  the host's generative edit (SOURCE / --no-g when there is no G)
  PARAMS_JSON the reading's parameters: "keep", "moves", optionally "key_light" and
              "reframe": {"rotate": deg, "persp": [8 numbers], "box": [l, t, r, b], "zoom": z, "center": [x, y],
                          "allow_aspect_change": true}   - the chosen crop (reframe_rules.md)
  --g-direct  main route ("修"): G's own pixels with keep restore, read-only sentinels, reframe (keeps >= 75 % of the
              frame and a long side >= 1000 px, else delivered uncropped) and highlight trim. Only hard failures
              count. A first draft with scene mismatch, alignment failure, time shift or new clipping requests draw 2.
              A second draft with time shift or new clipping goes directly to quick N. Other hard failures retain the
              look fallback. Colour drift, sentinels and physics are report-only.
              (--ghost-residual-limit=F only changes the reported ghost check)
  --quick-n   non-generative / strictly faithful, or no G: quick_n.py, a few seconds.
v1.6.3 look route (look_route.py: the original's pixels re-toned with G's light and colour, then crop and trim):
  * either draw of a very dark original (median L* < 15, > 60 % below L* 20) or one whose keep boxes cover > 40 % of the
    frame tries the look route first; the finished candidate is checked after crop and highlight protection;
  * on other hard G-direct failures it is tried before quick N; with --g-prev=G1 on
    draw 2 it uses whichever eligible draft has the lower texture sentinel.
  * v1.6.8: when the G-direct photo would be far too dark (steps.g_first.too_dark), this route uses the same draft - no
    redraw - and quick N follows only if it fails. A look with a keep box that shows as a patch (steps.look.keep_edges) is
    not delivered.
  * v1.6.8: the same when a kept text or person cannot be put back into G's picture without a visible join
    (steps.g_first.restore.shows). Other boxes are then left as G drew them (steps.g_first.restore.released).
  Verdict DELIVER_LOOK; label "原片像素 + G 光色". A rejected look candidate is never delivered.
v1.6.2: the v1.4 default route (no flag: finish.py -> settle.py -> harmonize.py ...) and its options (--g-drift,
--lt-opts, --texture, --settled) were removed from the package; the scripts are archived in the repository's
legacy/v1.4 folder. Results of --g-direct and --quick-n are unchanged (checked pixel by pixel on the regression set).
v1.6.5 receipt summary: every receipt gets a "summary" block (added; no existing field is removed or renamed) with
  skill_version, mode, source_file, source_size, output_size, output_exists, g_draw (null unless --g-draw was given),
  status, label and reframed. Values that cannot be read are null and listed in summary.missing - never guessed.
  It is written after the image work, so it never changes a pixel. optional/batch_check.py reads it at the end of a batch.
  v1.6.8: summary.commit is the commit the code was packaged from (+changed: edited since; unknown: a copy without it).
Trial 2026-12-29: unless the photo is dark (median L* < 20) or --genre=museum, a usable G is never delivered itself: the look
  route gives the photo's own pixels with G's light on the subject (subject_light.py); verdict DELIVER_LOOK (main route).
v1.6.6: pass genre to both look-route entries for night-aware transfer and enforce the shared crop limits.
Deterministic; never asks; does not call G.
"""
import contextlib, io, json, os, re, runpy, subprocess, sys, warnings
from pathlib import Path

from ps_common import WORKING_PNG

HERE = Path(__file__).resolve().parent
SKILL_VERSION = 'v1.6.9'
KNOWN_SWITCHES = {'--g-direct', '--quick-n', '--no-g'}
KNOWN_OPTIONS = {'genre', 'g-draw', 'g-prev', 'redraw-reason', 'ghost-residual-limit'}
LABELS = (('DELIVER_LOOK', '原片像素 + G 光色'), ('DELIVER_QUICK_N', 'N 直出'), ('DELIVER', 'G 直出 + 细节贴回'))


def commit():
    """The commit this code comes from: git archive writes it into COMMIT when the zip is built; a checkout asks git."""
    package = HERE.parent
    try:
        packed = (package / 'COMMIT').read_text(encoding='utf-8').strip()
    except OSError:
        return 'unknown'
    if re.fullmatch('[0-9a-f]{40}', packed):
        return packed[:12]
    git = lambda *a: subprocess.run(['git', '-C', str(package), *a], capture_output=True, text=True)
    try:
        top = git('rev-parse', '--show-toplevel', 'HEAD')
        if top.returncode:
            return 'unknown'
        folder, head = top.stdout.split('\n')[:2]
        # not some other repository that this copy happens to lie in
        if Path(folder).resolve() / 'photographic-studio' != package.resolve() or git('ls-files', '--error-unmatch', 'COMMIT').returncode:
            return 'unknown'
        return head[:12] + ('+changed' if git('diff', '--quiet', 'HEAD', '--', '.').returncode else '')
    except OSError:
        return 'unknown'


def image_size(path):
    try:
        from PIL import Image
        with Image.open(path) as im:
            return list(im.size)
    except Exception:
        return None


def summary(rec, src, out, mode, g_draw):
    """v1.6.5: the fixed fields a batch check and a human reader need, read from what is really on disk."""
    verdict = str(rec.get('verdict') or '')
    output = rec.get('output')
    exists = bool(output) and Path(output).is_file() and Path(output).stat().st_size > 0
    status = ('DELIVER' if verdict.startswith('DELIVER') else 'REDRAW_G' if verdict.startswith('REDRAW_G')
              else 'STOP' if verdict.startswith('STOP') else 'UNKNOWN')
    label = None
    if status == 'DELIVER':
        label = next(name for prefix, name in LABELS if verdict.startswith(prefix))
        steps = rec.get('steps', {})
        frames = [steps.get('reframe'), steps.get('g_first', {}).get('reframe'),
                  steps.get('look', {}).get('reframe'), steps.get('quick_n', {}).get('reframe')]
        reframed = any(isinstance(f, dict) and f.get('verdict') == 'REFRAMED' for f in frames)
        if reframed:
            label += '＋重构'
    else:
        reframed = None
    s = {'skill_version': SKILL_VERSION, 'commit': commit(), 'mode': mode, 'source_file': Path(src).name,
         'source_size': image_size(src), 'output_size': image_size(output) if exists else None,
         'output_exists': exists, 'g_draw': g_draw, 'status': status, 'label': label, 'reframed': reframed}
    needed = ['source_size'] + (['g_draw'] if mode == 'g-direct' else []) + (['output_size'] if status == 'DELIVER' else [])
    s['missing'] = [k for k in needed if s[k] is None]
    if status == 'DELIVER' and not exists:
        s['missing'].append('output_file')
    return s


def tool(name, *args):
    """Run a tool and return its JSON report (or the error). v1.6.9: in this process, exactly as a script would run, so a
    phone does not start Python and load numpy again for every step. If anything goes wrong there, as its own process.
    No -I: hosts often install OpenCV in the user's site-packages, which -I hides (2026-11-21: cv2 'missing' in ChatGPT)."""
    argv, path, out = sys.argv, list(sys.path), io.StringIO()
    before = os.environ.get(WORKING_PNG)
    os.environ[WORKING_PNG] = '1'                                  # what a step writes here is read by the next one only
    try:
        sys.dont_write_bytecode = True                             # no __pycache__ in the package: its hash list stays exact
        sys.argv = [str(HERE / name), *map(str, args)]
        sys.path.insert(0, str(HERE))
        try:
            with contextlib.redirect_stdout(out), warnings.catch_warnings():
                warnings.simplefilter('ignore')
                runpy.run_path(str(HERE / name), run_name='__main__')
        except SystemExit:
            pass
        return json.loads(out.getvalue())
    except Exception:
        pass
    finally:
        sys.argv, sys.path[:] = argv, path
        if before is None:
            del os.environ[WORKING_PNG]
        else:
            os.environ[WORKING_PNG] = before
    p = subprocess.run([sys.executable, '-B', str(HERE / name), *map(str, args)], capture_output=True, text=True)
    try:
        return json.loads(p.stdout)
    except Exception:
        return {'verdict': f'TOOL_ERROR (exit {p.returncode})', 'stderr': p.stderr[-400:]}


def reframe_args(rf):
    a = []
    if rf.get('persp'): a += ['--persp', ','.join(str(x) for x in rf['persp'])]
    if rf.get('rotate'): a += ['--rotate', str(rf['rotate'])]
    if rf.get('box'): a += ['--box', ','.join(str(x) for x in rf['box'])]
    elif rf.get('zoom'): a += ['--zoom', str(rf['zoom'])] + (['--center', ','.join(str(x) for x in rf['center'])] if rf.get('center') else [])
    if rf.get('allow_aspect_change'): a += ['--allow-aspect-change']
    return a


def backend():
    """v1.4.4: which image backend this host ran (opencv, or the numpy cvlite stand-in)."""
    try:
        import cv2  # noqa: F401
        return 'opencv'
    except ImportError:
        return 'cvlite'


def main():
    args = sys.argv[1:]
    a, opt, unknown = [], {}, []
    i = 0
    while i < len(args):
        arg = args[i]
        i += 1
        if not arg.startswith('--'):
            a.append(arg)
            continue
        key, equals, value = arg[2:].partition('=')
        if equals and key in KNOWN_OPTIONS:
            opt[key] = value
        elif arg not in KNOWN_SWITCHES:
            unknown.append(arg)
            if not equals and key in KNOWN_OPTIONS and i < len(args) and not args[i].startswith('--'):
                unknown.append(args[i])
                i += 1
    if unknown:
        print('pipeline.py: 未识别的参数已忽略（照常处理）：' + ', '.join(unknown), file=sys.stderr)
    if len(a) < 4: sys.exit(__doc__)
    src, g, pj, out = a[:4]; rec_p = a[4] if len(a) > 4 else None
    genre = opt.get('genre')
    params = json.loads(Path(pj).read_text(encoding='utf-8') or '{}') if Path(pj).exists() else {}
    rec = {'tool': f'pipeline.py {SKILL_VERSION}', 'backend': backend(), 'steps': {}, 'next': []}
    direct = '--g-direct' in sys.argv

    mode = 'quick-n' if '--quick-n' in sys.argv else 'g-direct' if direct else None
    g_draw_opt = opt.get('g-draw')
    g_draw = int(g_draw_opt) if g_draw_opt in ('1', '2') else None

    redraw_reason = opt.get('redraw-reason')
    if redraw_reason is not None:
        kind, _, detail = redraw_reason.partition(':')
        if mode != 'g-direct' or g_draw != 2 or kind not in ('code', 'model') or not detail.strip():
            sys.exit('pipeline.py: --redraw-reason requires --g-direct --g-draw=2 and code:<reason> or model:<location>')

    def emit():
        rec['summary'] = summary(rec, src, out, mode, g_draw)
        rec['summary']['unknown_options'] = unknown
        if redraw_reason is not None:
            rec['summary']['redraw_reason'] = redraw_reason
        text = json.dumps(rec, ensure_ascii=False, indent=1)
        if rec_p: Path(rec_p).write_text(text, encoding='utf-8')
        print(text)
        return 0

    def request_redraw(verdict):
        Path(out).unlink(missing_ok=True)
        rec['output'] = None
        rec['verdict'] = verdict + ' | NEXT: ' + ' / '.join(rec['next'])
        return emit()

    def deliver_quick_n(reason):
        # v1.5.0: the fast non-generative safety net (seconds, not the legacy default route's minutes)
        from quick_n import run as quick
        rec['steps']['quick_n'] = quick(src, params, out)
        ok = rec['steps']['quick_n']['verdict'] == 'DELIVER_QUICK_N'
        rec['output'] = str(out) if ok else None
        rec['verdict'] = ('DELIVER_QUICK_N' if ok else 'STOP: quick N failed') + (f' ({reason})' if reason else '')
        return emit()

    if '--quick-n' in sys.argv:
        return deliver_quick_n(None)
    def deliver_look(drafts, reason, *, used_draw=None):
        # v1.6.3: the original's pixels with G's light and colour; None when it cannot be done
        from look_route import run as look
        steps = look(src, drafts, params, out, reason, genre=genre)
        rec['steps']['look'] = steps
        if steps.get('verdict') != 'DELIVER_LOOK':
            Path(out).unlink(missing_ok=True)
            return None
        if used_draw is not None:
            steps['g_used_draw'] = used_draw
        from g_first import QUICK_N
        for notes in (rec['next'], rec['steps'].get('g_first', {}).get('next', [])):
            notes[:] = [note for note in notes if note != QUICK_N]     # it was about to be quick N; now it is not
        rec['output'] = str(out)
        rec['verdict'] = f'DELIVER_LOOK ({reason})'
        return emit()

    if not direct:
        sys.exit('pipeline.py: give --g-direct (main route) or --quick-n. The v1.4 default route (finish.py, '
                 'settle.py, harmonize.py ...) was removed from the package in v1.6.2; it is archived in the '
                 "repository's legacy/v1.4 folder.")
    if direct:
        from g_first import resolve_ghost_limit, run
        from redraw_checks import HINT

        skip_reason = None
        if '--no-g' in sys.argv or Path(src).resolve() == Path(g).resolve():
            skip_reason = 'no G'
        cli_limit = opt.get('ghost-residual-limit')
        try:
            cli_limit = None if cli_limit is None else float(cli_limit)
            draw = int(opt.get('g-draw', 1))
            if draw not in (1, 2):
                raise ValueError('--g-draw must be 1 or 2')
            resolve_ghost_limit(params, cli_limit)   # v1.6.3 fix: bad options fail before the look route as well
        except ValueError as exc:
            sys.exit(f'pipeline.py: {exc}')
        if skip_reason is None:
            from look_route import triggers
            from keep_regions import regions_of
            rule = rec['steps']['look_trigger'] = triggers(src, regions_of(params))
            if rule['straight_to_look']:
                why = 'very dark original' if rule['very_dark'] else 'keep boxes cover > 40 % of the frame'
                done = deliver_look([g], why)
                if done is not None:
                    return done
                failure = rec['steps']['look'].get('objective_failure')
                if failure:
                    if draw == 1:
                        rec['next'].append(HINT)
                        return request_redraw('REDRAW_G: ' + failure)
                    return deliver_quick_n('look candidate: ' + failure)
                previous = opt.get('g-prev')
                if draw == 2 and previous and Path(previous).is_file() and Path(previous).resolve() != Path(g).resolve():
                    # A transfer error left no candidate. The previous draft can
                    # still supply a separately checked look.
                    rec['steps']['look_failed_draw_2'] = rec['steps']['look']
                    done = deliver_look([previous], why, used_draw=1)
                    if done is not None:
                        return done
                    failure = rec['steps']['look'].get('objective_failure')
                    if failure:
                        return deliver_quick_n('look candidate: ' + failure)
        own_pixels = False
        if skip_reason is None:
            from subject_light import wanted
            own_pixels = wanted(rec['steps']['look_trigger'].get('median_L', 0), genre)
        try:
            trial = run(src, g, params, out, genre, skip_reason=skip_reason,
                        ghost_residual_limit_cli=cli_limit, direct=direct, draw=draw, checks_only=own_pixels)
        except ValueError as exc:
            sys.exit(f'pipeline.py: {exc}')
        rec['steps'].update(trial['steps'])
        rec['next'].extend(trial['next'])
        if trial['verdict'].startswith('REDRAW_G'):
            return request_redraw(trial['verdict'])
        if trial['verdict'] == 'G_USABLE':
            # trial 2026-12-29: gardens, buildings, streets, daylight: the photo's own pixels with G's light on the subject
            done = deliver_look([g], 'main route')
            if done is not None:
                return done
            failure = rec['steps']['look'].get('objective_failure')
            failure = failure or str(rec['steps']['look'].get('verdict'))
            if draw == 1 and not rec['steps']['look'].get('keep_failure'):      # one more G before the weaker quick N
                rec['next'].append(HINT)
                return request_redraw('REDRAW_G: ' + failure)
            return deliver_quick_n('look candidate: ' + failure)
        if trial['verdict'] in ('TOO_DARK', 'KEEP_SHOWS'):
            Path(out).unlink(missing_ok=True)
            why = 'G draft too dark' if trial['verdict'] == 'TOO_DARK' else 'a kept text or person would show as pasted'
            done = deliver_look([g], why)
            if done is not None:
                return done
            failure = rec['steps']['look'].get('objective_failure') or rec['steps']['look'].get('keep_failure')
            return deliver_quick_n(why + (f'; look candidate: {failure}' if failure else ''))
        if trial['verdict'].startswith('FALLBACK'):
            # v1.5.0: a hard G failure delivers quick N in the same command (a few seconds)
            Path(out).unlink(missing_ok=True)
            reason = 'G hard failure: ' + trial['verdict'].removeprefix('FALLBACK: ')
            objective_failure = rec['steps']['g_first'].get('objective_failure')
            if skip_reason is None and not objective_failure and not rec['steps'].get('look'):
                previous = opt.get('g-prev')
                drafts = [g]
                used_draw = None
                if draw == 2 and previous and Path(previous).is_file():
                    # Recheck the previous draft as G-direct would have done. The CLI
                    # reason is optional and is only used for the receipt.
                    prior = run(src, previous, params, None, genre,
                                ghost_residual_limit_cli=cli_limit, direct=direct, draw=2)
                    prior_steps = prior['steps']['g_first']
                    prior_failure = prior_steps.get('objective_failure')
                    if prior_failure:
                        rec['steps']['look_excluded_drafts'] = [{'g': Path(previous).name, 'reason': prior_failure}]
                    elif trial['verdict'] == 'FALLBACK: cannot align' and prior_steps['align']['ok']:
                        # The current draft already failed the same registration
                        # used by look selection. Only the previous one is viable.
                        drafts = [previous]
                        used_draw = 1
                    else:
                        drafts.insert(0, previous)
                done = deliver_look(drafts, reason, used_draw=used_draw)
                if done is not None:
                    return done
                look_failure = rec['steps']['look'].get('objective_failure') or rec['steps']['look'].get('keep_failure')
                if look_failure:
                    reason = 'look candidate: ' + look_failure
            return deliver_quick_n(reason)
        if trial['verdict'] in ('DELIVER_G_FIRST', 'DELIVER_G_DIRECT'):
            rec['output'] = str(out)
            degraded = trial['steps']['g_first']['degraded']
            rec['verdict'] = ('DELIVER | G_FIRST_DEGRADED: ' + ', '.join(degraded)
                              if degraded else trial['verdict'])
            return emit()
        rec['output'] = None
        rec['verdict'] = 'STOP: unexpected g_first verdict ' + str(trial['verdict'])
        return emit()


if __name__ == '__main__':
    raise SystemExit(main())
