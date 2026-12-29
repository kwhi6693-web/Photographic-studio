"""Thin wrappers around the deterministic tools of the installed skill (photographic-studio/optional), the single source of
truth. Only full_res.py, which a phone never needs, still comes from the archive (legacy/v1.4/optional)."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

PACKAGE_TOOLS = Path(__file__).resolve().parents[2] / 'photographic-studio' / 'optional'


class ToolError(RuntimeError):
    pass


def srgb(path):
    """The picture upright and in sRGB, read the way the skill reads it (a Display P3 photo from an iPhone is converted)."""
    from PIL import Image
    spec = importlib.util.spec_from_file_location('ps_common', PACKAGE_TOOLS / 'ps_common.py')
    module = sys.modules.get('ps_common') or importlib.util.module_from_spec(spec)
    if 'ps_common' not in sys.modules:
        spec.loader.exec_module(module)
    with Image.open(path) as opened:
        return module.as_srgb(opened)


class Tools:
    def __init__(self, tools_dir: Path, timeout_s: int = 900, archive: Path | None = None):
        self.dir, self.archive = Path(tools_dir), Path(archive) if archive else None
        self.timeout = timeout_s
        if not (self.dir / 'pipeline.py').exists():
            raise ToolError(f'tools not found in {self.dir}')

    def run(self, tool: str, *args) -> dict:
        folder = self.archive if tool == 'full_res.py' and self.archive else self.dir
        cmd = [sys.executable, '-B', str(folder / tool), *map(str, args)]
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=self.timeout)
        except subprocess.TimeoutExpired:
            raise ToolError(f'{tool} took longer than {self.timeout} s')
        try:
            return json.loads(p.stdout)
        except json.JSONDecodeError:
            raise ToolError(f'{tool} failed ({p.returncode}): {p.stderr[-800:] or p.stdout[-800:]}')

    def pipeline(self, src, g, params, out, receipt, genre=None, draw=1, previous=None, reason=None) -> dict:
        """Everything after the G call: exactly the command SKILL.md step 4 gives the agent."""
        extra = [f'--genre={genre}'] if genre in ('museum', 'night') else []
        if draw == 2:
            extra += [f'--g-prev={previous}', f'--redraw-reason=code:{reason}']
        return self.run('pipeline.py', src, g, params, out, receipt, '--g-direct', f'--g-draw={draw}', *extra)

    def quick_n(self, src, params, out, receipt) -> dict:
        return self.run('pipeline.py', src, src, params, out, receipt, '--quick-n')
