"""Replay provider: answers from a recorded run (a folder with params.json, g.png and optionally receipt.json / brief.json; g2.png, if any, is
the second draw),
so the whole pipeline can run offline, in tests and in CI, and reproduce a real agent run exactly."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from .base import ImageEditor, NotConfigured, Usage, VisionModel


def _dir(folder: str) -> Path:
    d = Path(folder or '')
    if not folder or not d.is_dir():
        raise NotConfigured(f'replay: folder not found: {folder!r}')
    return d


class ReplayVision(VisionModel):
    def __init__(self, folder: str):
        self.dir, self.usage = _dir(folder), Usage()

    def brief(self, image_path, user_text):
        self.usage.calls += 1
        if (self.dir / 'brief.json').exists():
            return json.loads((self.dir / 'brief.json').read_text(encoding='utf-8'))
        params = json.loads((self.dir / 'params.json').read_text(encoding='utf-8'))
        museum = (self.dir / 'receipt.json').exists() and json.loads(
            (self.dir / 'receipt.json').read_text(encoding='utf-8')).get('genre') == 'museum'
        # recorded before v1.6: the old keys (keep_regions, exposure ...) mean nothing to the present tools
        keep = [k for k in params.get('keep') or [] if isinstance(k, dict)]
        return {'recorded': True, 'genre': 'museum' if museum and keep else 'landscape', 'keep': keep,
                'reframe': params.get('reframe') or {}, 'subject': 'the subject', 'light': 'directional', 'moves': []}


class ReplayEditor(ImageEditor):
    def __init__(self, folder: str):
        self.dir, self.usage = _dir(folder), Usage()

    def edit(self, image_path, prompt, out_path):
        self.usage.calls += 1
        gs = sorted(self.dir.glob('g*.png'))                       # g.png or g1.png, then g2.png
        src = gs[min(self.usage.calls - 1, len(gs) - 1)]
        shutil.copy(src, out_path)
        return out_path
