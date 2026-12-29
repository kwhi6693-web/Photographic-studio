"""What the two models are told. Nothing is written twice: the reading rules, the G prompt and its extra sentences are taken
from the installed skill (photographic-studio/SKILL.md and references/), so the engine always says what the skill says.
A sentence that can no longer be found there raises PromptError instead of being left out."""
from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[2] / 'photographic-studio'
GENRES = ('garden', 'architecture', 'interior', 'landscape', 'night', 'still_life', 'museum', 'street')
FULL_FRAME = [0.0, 0.0, 1.0, 1.0]


class PromptError(RuntimeError):
    """SKILL.md no longer holds a sentence the engine needs."""


@lru_cache(maxsize=None)
def page(name: str, package: Path = PACKAGE) -> str:
    return (Path(package) / name).read_text(encoding='utf-8')


def between(text: str, start: str, end: str) -> str:
    i = text.find(start)
    j = text.find(end, i + 1)
    if i < 0 or j < 0:
        raise PromptError(f'SKILL.md: cannot find the part from {start!r} to {end!r}')
    return text[i:j]


def sentence(start: str, package: Path = PACKAGE) -> str:
    """The sentence in `code marks` in SKILL.md that begins like this."""
    m = re.search('`(' + re.escape(start) + '[^`]*)`', page('SKILL.md', package))
    if not m:
        raise PromptError(f'SKILL.md: no sentence begins with {start!r}')
    return m.group(1)


def template(package: Path = PACKAGE) -> str:
    m = re.search(r'  ```\n(  Edit the provided photo.*?)  ```\n', page('SKILL.md', package), re.S)
    if not m:
        raise PromptError('SKILL.md: the G prompt was not found')
    return re.sub('^  ', '', m.group(1), flags=re.M).strip()


def brief_system(package: Path = PACKAGE) -> str:
    step = between(page('SKILL.md', package), '**第 1 步 读片', '**第 2 步 核对框位')
    style = between(page('references/story_style.md', package), '## 1.', '## 3.')
    genres = '\n\n'.join(page(f'references/genres/{g}.md', package) for g in GENRES if g != 'museum')
    return ('You are the reading eye of Photographic Studio. Read ONE photo and answer with JSON only, following step 1 of the '
            'skill below. Instead of writing a params file and a record line, fill in the fields of the schema:\n'
            '- portrait: true when a person is the main subject (this service does not retouch portraits).\n'
            '- genre: museum for an exhibit in a showcase, otherwise the page that fits.\n'
            '- light: "directional" for sun, low sun or lamps; "flat" for overcast, rain, mist or even light. It chooses the fixed '
            'first move; do not repeat that move.\n'
            '- subject: the subject in English, a few words. moves: the 1 to 3 further moves in English, light and colour only, '
            'no numbers.\n'
            '- mostly_dark, grey_sky, real_gloss: whether the conditions for the extra sentences of the prompt hold.\n'
            '- keep: what must stay the original\'s own pixels, each with a tight box [left, top, right, bottom] in fractions 0-1.\n'
            '- crop: rotate in degrees (0 = none) and box in fractions (0, 0, 1, 1 = no crop), with one line of reason.\n\n'
            + step + '\n\n' + style + '\n\n' + page('references/craft_reading.md', package) + '\n\n' + genres)


BRIEF_USER = 'Read this photo and return the JSON.'
_BOX = {'type': 'array', 'items': {'type': 'number'}}
_TEXT, _YES = {'type': 'string'}, {'type': 'boolean'}


def _object(**fields):
    return {'type': 'object', 'additionalProperties': False, 'required': list(fields), 'properties': fields}


BRIEF_SCHEMA = _object(
    portrait=_YES, genre={'type': 'string', 'enum': list(GENRES)}, light={'type': 'string', 'enum': ['directional', 'flat']},
    point=_TEXT, style=_TEXT, subject=_TEXT, moves={'type': 'array', 'items': _TEXT},
    mostly_dark=_YES, grey_sky=_YES, real_gloss=_YES,
    keep={'type': 'array', 'items': _object(what=_TEXT, box=_BOX)},
    crop=_object(rotate={'type': 'number'}, box=_BOX, reason=_TEXT))


def _box(value):
    try:
        x0, y0, x1, y1 = (min(1.0, max(0.0, float(v))) for v in value)
    except (TypeError, ValueError):
        return None
    return [round(v, 4) for v in (x0, y0, x1, y1)] if x1 - x0 >= 0.005 and y1 - y0 >= 0.005 else None


def clean_brief(raw: dict) -> dict:
    """Whatever the model answered, in a form the rest of the engine can rely on."""
    b = {k: str(raw.get(k) or '')[:300] for k in ('point', 'style', 'subject')}
    b.update({k: raw.get(k) is True for k in ('portrait', 'mostly_dark', 'grey_sky', 'real_gloss')})
    b['genre'] = raw.get('genre') if raw.get('genre') in GENRES else 'landscape'
    b['light'] = 'flat' if raw.get('light') == 'flat' else 'directional'
    b['moves'] = [str(m).strip().rstrip('.')[:300] for m in list(raw.get('moves') or [])[:3] if str(m).strip()]
    b['keep'] = [{'what': str(k.get('what') or '')[:80], 'box': box, 'mode': 'content'}
                 for k in list(raw.get('keep') or []) if isinstance(k, dict) and (box := _box(k.get('box')))]
    crop = raw.get('crop') if isinstance(raw.get('crop'), dict) else {}
    try:
        turn = round(min(5.0, max(-5.0, float(crop.get('rotate') or 0))), 2)
    except (TypeError, ValueError):
        turn = 0.0
    b['reframe'], b['crop_reason'] = {}, str(crop.get('reason') or '')[:300]
    if abs(turn) >= 0.1:
        b['reframe']['rotate'] = turn
    box = _box(crop.get('box'))
    if box and box != FULL_FRAME:
        b['reframe'].update(box=box, allow_aspect_change=True)
    return b


def g_prompt(brief: dict, package: Path = PACKAGE) -> str:
    """The skill's own prompt with this photo's moves and the extra sentences whose condition holds."""
    flat, subject = brief.get('light') == 'flat', brief.get('subject') or 'the subject'
    first = sentence('no spotlight: the frame edges' if flat else 'let the existing side light gather on', package)
    moves = '; '.join([first.replace('<主角>', subject), *brief.get('moves', [])])
    text, count = re.subn(r'<第 1 步[^>]*>', lambda _: moves, template(package))
    if count != 1:
        raise PromptError('SKILL.md: the G prompt has no single place for the moves')
    if brief.get('mostly_dark'):
        text = text.replace('real depth and local contrast', 'real depth')
    extra = [sentence(start, package) for wanted, start in (
        (brief.get('grey_sky'), 'keep the overcast sky smooth'),
        (brief.get('real_gloss'), 'keep the real glaze')) if wanted]
    return '\n'.join([text, *(s[0].upper() + s[1:].rstrip('.') + '.' for s in extra)])
