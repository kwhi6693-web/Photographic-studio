"""v1.6.8 wording: what the user reads is fixed text, and the rules the version promised not to touch are untouched."""
import re

import pytest

from conftest import PKG
from test_v167 import baseline_v167  # noqa: F401  (fixture)

SOURCES = [
    '这张由 AI 重画，招牌和行人用回了原片。',
    '这张由 AI 重画。',
    '细节都来自原片，只借了 AI 的光和颜色。',
    'AI 画的那稿没达标，这张没用它，只在原片上调了光和颜色。',
    '这张没经 AI 重画，直接在原片上调了光和颜色。',
    '这张由 AI 直接重画，没和原片核对细节，文字和招牌请你看一眼。',
]
FIXED = [
    '成片（存这张）', '中间稿（AI 画的，对照用）',
    '上面那张是 AI 画的中间稿，不要存；请存下面写着“存这张”的成片。',
    '上面的 AI 稿没达标，已经不用了，不要存；请存下面写着“存这张”的成片。',
    '上面的图都不是成片，请存下面写着“存这张”的。',
    '存进相册：点开成片链接，存到“文件” → 在“文件”里打开 → 分享 → 存储图像。',
    '存进相册：点开上面这张图，直接保存就行。',
]
ENGLISH = [
    'Finished photo (save this one)',
    'AI draft (for comparison)',
    'The picture above is an AI draft. Don\'t save it. Save the finished photo below, marked "save this one".',
    'The AI draft above wasn\'t good enough and isn\'t being used. Don\'t save it. '
    'Save the finished photo below, marked "save this one".',
    'The pictures above are not the finished photos. Save the ones below marked "save this one".',
    'This photo was redrawn by AI; the signs and people are from your original.',
    'This photo was redrawn by AI.',
    'All the detail is from your original; only the light and colour come from AI.',
    'The AI draft wasn\'t good enough, so this one doesn\'t use it: only the light and colour of your original were adjusted.',
    'Not redrawn by AI: only the light and colour of your original were adjusted.',
    'This photo was redrawn by AI and not checked against your original. Please check any text and signs.',
    'To save to Photos: tap the finished photo link and save it to Files → open it in Files → Share → Save Image.',
    'To save to Photos: open the picture above and save it.',
]


def text(name, package=PKG):
    return (package / name).read_text(encoding='utf-8')


@pytest.mark.parametrize('name', ['SKILL.md', 'references/delivery.md'])
def test_every_fixed_chinese_line_is_there(name):
    page = text(name)
    assert [line for line in SOURCES + FIXED if f'`{line}`' not in page] == []


def test_every_fixed_english_line_is_there():
    page = text('references/delivery.md')
    assert [line for line in ENGLISH if f'`{line}`' not in page] == []


def test_examples_do_not_leak_working_words():
    page = text('references/delivery.md')
    shown = '\n'.join(line for line in page[page.index('## 完整例子'):].splitlines() if line.startswith('>'))
    assert shown.count('成片（存这张）') == 5
    leaked = re.findall(r'\b[GN]\b|T[1-4]|keep|导演单|回执|路线|哨兵|直出|贴回|重构|看点|REDRAW', shown + ''.join(SOURCES + FIXED))
    assert leaked == []


def test_old_delivery_wording_is_gone():
    pages = {p.relative_to(PKG).as_posix(): p.read_text(encoding='utf-8') for p in PKG.rglob('*.md') if p.name != 'README.md'}
    for old in ('未做确定性检查', '以下是成片', '成片标签', '标签写'):
        assert [name for name, page in pages.items() if old in page] == []


def test_reading_prompt_crop_and_redraw_rules_match_v167(baseline_v167):  # noqa: F811
    old_package = baseline_v167.parents[1]
    new, old = text('SKILL.md'), text('SKILL.md', old_package)
    part = lambda page: page[page.index('## 3. “修”'):page.index('**第 5 步 交付**')]
    assert part(new).replace('回执标签为 `', '标签写 `') == part(old)
    prompt = lambda page: re.search(r'  ```\n(  Edit the provided photo.*?)  ```\n', page, re.S).group(1)
    assert prompt(new) == prompt(old)

    outside = lambda page: re.sub(r'(## 4\. 交付时说什么\n).*?(?=## 5\. )', r'\1', page, flags=re.S)
    assert outside(text('references/story_style.md')) == outside(text('references/story_style.md', old_package))
    changed = {'references/story_style.md', 'references/delivery.md', 'references/capability_tiers.md'}
    for page in (old_package / 'references').rglob('*.md'):
        name = page.relative_to(old_package).as_posix()
        if name not in changed:
            assert text(name) == page.read_text(encoding='utf-8'), name
    for name in ('reframe.py', 'check_g_output.py'):
        assert (PKG / 'optional' / name).read_bytes() == (old_package / 'optional' / name).read_bytes()
