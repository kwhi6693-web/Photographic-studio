"""The skill's main route as code: what SKILL.md section 3 asks the agent to do, without the agent.

    studio.run(photo, out_dir) -> Result     one photo in, one finished photo out (or a clear reason why not)

Order: brief (vision model) -> portrait? stop -> G (image model) -> pipeline.py --g-direct -> it asks for a redraw? G once
more, draw 2 -> final. No G (not configured, network) -> pipeline.py --quick-n. A photo larger than the working size gets
its light and colour carried back to full size, then the crop. Every step is timed and written to receipt.json, together
with pipeline.py's own receipts; model usage and estimated cost too.
"""
from __future__ import annotations

import json
import shutil
import time
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageOps

from . import prompts
from .config import EngineConfig
from .providers import ImageEditor, NotConfigured, ProviderError, VisionModel, make_editor, make_vision
from .tools import ToolError, Tools, srgb

VERSION = '3.0.0'
MIN_AREA, MIN_LONG_SIDE = 0.75, 1000          # the skill's crop limits


@dataclass
class Result:
    status: str                      # 'done' | 'unsupported' | 'failed'
    final: str | None = None
    route: str = ''                  # the skill's own label, for example 'G 直出 + 细节贴回'
    reason: str = ''
    receipt: dict = field(default_factory=dict)


class Studio:
    def __init__(self, cfg: EngineConfig, vision: VisionModel | None = None, editor: ImageEditor | None = None):
        self.cfg = cfg
        self.tools = Tools(cfg.tools_dir, timeout_s=max(900, cfg.timeout_s), archive=cfg.archive_dir)
        self.vision = vision or make_vision(cfg.vision, cfg)
        self.editor = editor or make_editor(cfg.editor, cfg)

    def _working_copy(self, photo: Path, out: Path) -> tuple[Path, bool]:
        """The picture everything works on, and whether it is smaller than the photo."""
        with Image.open(photo) as opened:
            im = ImageOps.exif_transpose(opened)
            if max(im.size) <= self.cfg.work_size and photo.suffix.lower() in ('.jpg', '.jpeg', '.png'):
                dst = out / ('original' + photo.suffix.lower())
                shutil.copy(photo, dst)
                return dst, False
            icc, s = im.info.get('icc_profile'), min(1, self.cfg.work_size / max(im.size))
            im = im.convert('RGB').resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
        dst = out / 'original.jpg'
        im.save(dst, 'JPEG', quality=95, icc_profile=icc)
        return dst, s < 1

    def _draw(self, src: Path, prompt: str, out: Path, rec: dict) -> Path:
        n = rec['g_calls'] = rec['g_calls'] + 1
        t, g = time.time(), out / f'g{n}.png'
        self.editor.edit(str(src), prompt, str(g))
        rec['steps'].append({'step': f'g{n}', 'seconds': round(time.time() - t, 1), 'prompt': prompt})
        return g

    def _finish(self, name: str, rec: dict, call, *args, **options) -> dict:
        t, report = time.time(), call(*args, **options)
        rec['steps'].append({'step': name, 'seconds': round(time.time() - t, 1), 'verdict': str(report.get('verdict'))[:200]})
        return report

    def _full_size(self, photo: Path, src: Path, final: Path, report: dict, reframe: dict, out: Path, rec: dict) -> Path:
        """Light and colour back onto the photo as it was shot; the margin G did not reach and the crop follow there."""
        trim = report['steps'].get('g_first', {}).get('edge_trim', {}).get('px_trimmed_left_top_right_bottom', [0, 0, 0, 0])
        if not report['summary']['label'].startswith('G 直出'):
            trim = [0, 0, 0, 0]
        small, whole = srgb(src), srgb(photo)
        w, h, k = *small.size, whole.width / small.width
        edges = (trim[0], trim[1], w - trim[2], h - trim[3])
        small.crop(edges).save(out / 'work_part.png', compress_level=1)
        whole.crop(tuple(round(v * k) for v in edges)).save(out / 'photo_part.png', compress_level=1)
        large = out / 'final_full.jpg'
        t = time.time()
        back = self.tools.run('full_res.py', out / 'photo_part.png', out / 'work_part.png', final, large)
        rec['steps'].append({'step': 'full_res', 'seconds': round(time.time() - t, 1), 'verdict': back.get('verdict'),
                             'size': back.get('full_size')})
        for part in ('work_part.png', 'photo_part.png'):
            (out / part).unlink()
        if back.get('verdict') != 'PASS':              # it would not look like the finished photo: deliver that one
            large.unlink(missing_ok=True)
            large = final
        if reframe:
            args = [*(['--rotate', reframe['rotate']] if reframe.get('rotate') else []),
                    *(['--box', ','.join(map(str, reframe['box'])), '--allow-aspect-change'] if reframe.get('box') else [])]
            cropped = out / 'final_cropped.png'
            t, crop = time.time(), self.tools.run('reframe.py', large, cropped, *args)
            fits = crop['area_retained'] >= MIN_AREA and max(crop['output_size']) >= MIN_LONG_SIDE
            rec['steps'].append({'step': 'crop', 'seconds': round(time.time() - t, 1), 'size': crop['output_size'],
                                 'verdict': 'REFRAMED' if fits else 'SKIPPED_TOO_TIGHT'})
            if fits and large == final:
                shutil.copy(cropped, final)
            elif fits:
                Image.open(cropped).save(large, 'JPEG', quality=95, subsampling=0)
            cropped.unlink()
        return large

    def run(self, photo: str | Path, out_dir: str | Path) -> Result:
        photo, out = Path(photo), Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        t0 = time.time()
        rec: dict = {'engine': VERSION, 'photo': photo.name, 'steps': [], 'g_calls': 0}

        def done(res: Result) -> Result:
            rec['seconds_total'] = round(time.time() - t0, 1)
            rec['usage'] = {'vision': vars(self.vision.usage), 'editor': vars(self.editor.usage),
                            'cost_usd_estimate': round(self.vision.usage.cost_usd + self.editor.usage.cost_usd, 4)}
            rec.update(status=res.status, route=res.route, reason=res.reason)
            (out / 'receipt.json').write_text(json.dumps(rec, ensure_ascii=False, indent=1, default=str), encoding='utf-8')
            res.receipt = rec
            return res

        try:
            src, smaller = self._working_copy(photo, out)
            t, raw = time.time(), self.vision.brief(str(src), prompts.BRIEF_USER)
            brief = raw if raw.get('recorded') else prompts.clean_brief(raw)
            (out / 'brief.json').write_text(json.dumps(brief, ensure_ascii=False, indent=1), encoding='utf-8')
            rec['steps'].append({'step': 'brief', 'seconds': round(time.time() - t, 1), 'genre': brief.get('genre'),
                                 'point': brief.get('point'), 'style': brief.get('style')})
            if brief.get('portrait'):
                return done(Result('unsupported', reason='portrait: not retouched by this service'))
            reframe = brief.get('reframe') or {}
            params = out / 'params.json'
            params.write_text(json.dumps({'keep': brief.get('keep', []), **({'reframe': reframe} if reframe and not smaller else {})},
                                         ensure_ascii=False), encoding='utf-8')
            final, receipt, genre = out / 'final.png', out / 'tool_receipt.json', brief.get('genre')
            report = None
            try:
                prompt = prompts.g_prompt(brief)
                g = self._draw(src, prompt, out, rec)
                report = self._finish('draw 1', rec, self.tools.pipeline, src, g, params, final, receipt, genre)
                if report['summary']['status'] == 'REDRAW_G' and rec['g_calls'] < self.cfg.g_max_calls:
                    shutil.copy(receipt, out / 'tool_receipt_1.json')
                    why = report['verdict'].removeprefix('REDRAW_G: ').split(' | ')[0]
                    second = self._draw(src, prompt, out, rec)
                    report = self._finish('draw 2', rec, self.tools.pipeline, src, second, params, final, receipt, genre,
                                          draw=2, previous=g, reason=why)
            except ProviderError as e:
                rec['steps'].append({'step': 'g', 'error': str(e)[:400]})
            if report is None or report['summary']['status'] != 'DELIVER':
                report = self._finish('quick n', rec, self.tools.quick_n, src, params, final, receipt)
            rec['tool'] = report.get('summary')
            if report['summary']['status'] != 'DELIVER' or not final.exists():
                return done(Result('failed', reason=str(report.get('verdict'))[:600]))
            rec['final_physics'] = report['steps'].get('g_first', {}).get('physics_final')
            delivered = self._full_size(photo, src, final, report, reframe, out, rec) if smaller else final
            return done(Result('done', final=str(delivered), route=report['summary']['label']))
        except NotConfigured as e:
            return done(Result('failed', reason=f'not configured: {e}'))
        except (ProviderError, ToolError, prompts.PromptError, OSError) as e:
            return done(Result('failed', reason=str(e)[:600]))
