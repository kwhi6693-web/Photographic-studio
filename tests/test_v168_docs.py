"""v1.6.8 wording: what the user reads is fixed text, and the rules the version promised not to touch are untouched."""
import re

import pytest

from conftest import PKG, ROOT
from test_v167 import baseline_v167  # noqa: F401  (fixture)

SOURCES = [
    '细节都来自原片，只借了 AI 的光和颜色。',
    'AI 稿没达标，这张是直接在原片上修的。',
    '这张没用 AI 重画，是直接在原片上修的。',
    '这张由 AI 直接重画，没和原片核对细节，文字和招牌请你看一眼。',
]
FIXED = [
    '成片（存这张）', '中间稿（AI 画的，对照用）',
    '上面那张是 AI 画的中间稿，不要存；请存下面写着“存这张”的成片。',
    '上面的 AI 稿没达标，已经不用了，不要存；请存下面写着“存这张”的成片。',
    '上面的图都不是成片，请存下面写着“存这张”的。',
    '存进相册：点开成片链接，存到“文件” → 在“文件”里打开 → 分享 → 存储图像。',
    '存进相册：点开上面这张图，直接保存就行。',
    '存进相册：逐张点开上面的图，直接保存就行。',
]
ENGLISH = [
    'Finished photo (save this one)',
    'AI draft (for comparison)',
    'The picture above is an AI draft. Don\'t save it. Save the finished photo below, marked "save this one".',
    'The AI draft above wasn\'t good enough and isn\'t being used. Don\'t save it. '
    'Save the finished photo below, marked "save this one".',
    'The pictures above are not the finished photos. Save the ones below marked "save this one".',
    'The pictures above are not the finished photo. Save the one below marked "save this one".',
    'All the detail is from your original; only the light and colour come from AI.',
    'The AI draft wasn\'t good enough, so this photo was edited directly from your original instead.',
    'This photo wasn\'t redrawn by AI—it was edited directly from your original.',
    'This photo was redrawn by AI, and the details weren\'t checked against your original. Please take a quick look at any text or signs.',
    'To save to Photos: tap the finished photo link and save it to Files → open it in Files → Share → Save Image.',
    'To save to Photos: open the picture above and save it.',
    'To save to Photos: open each picture above and save it.',
    'Photo 1:',
    'Photo 2 couldn\'t be edited this time—(one short reason)—so there\'s no finished photo.',
    'You can try sending this photo again on its own.',
    'Photo 2 didn\'t come through. Please send it again.',
]


ADDED = [
    '、边缘切残且与主体无关的半截字或字母（裁掉不伤构图时才裁；裁不掉的留到第 2 步补框）',
    '\n\n再看一遍框外（准备裁掉的边缘不用管）：还有没有能辨认出字形或笔画的地方，例如柱子上的对联、被树叶挡住一半的招牌、远处的碑刻和贴纸。'
    '字小或只露出一半、但还能看出是字的，也算；已经糊成色块、看不出笔画的不算。有就一次补齐，再看一次预览。补漏只做这一轮。',
]
# what the command does with the draft: the user's decision of 2026-12-26, the redraw rules around it are the old ones
ROUTE = [
    ('工具会对齐、贴回 keep、裁掉 G 没画到的窄边、做构图裁切和高光保护。',
     '工具会检查并对齐 G 稿，把 G 的光和颜色用到原片的像素上，再做构图裁切和高光保护。G 画的像素不进成片。'),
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


def test_two_drafts_of_one_photo_have_a_signpost():
    for name in ('SKILL.md', 'references/delivery.md'):
        assert f'- 多张，或只有一张但补抽过、上面有两张 AI 稿：`{FIXED[4]}`' in text(name)


def test_fixed_lines_are_copied_and_overall_brightness_is_said():
    for name in ('SKILL.md', 'references/delivery.md'):
        page = text(name)
        assert '下面的路标、来源句、存图说明三项照抄模板原文，不缩短、不改写；只替换模板里明确标明按实际情况填写的部分' in page
        assert '直接说“整张压暗了”或“整张提亮了”，不能只说其中一处' in page


def test_no_page_says_that_the_drafts_pixels_are_delivered():
    for name in ('SKILL.md', 'references/delivery.md', 'references/capability_tiers.md'):
        assert not re.search(r'G 直出|DELIVER_G_DIRECT|这张由 AI 重画|redrawn by AI;', text(name))
    assert '| 原片像素 + G 光色 | `细节都来自原片，只借了 AI 的光和颜色。` |' in text('SKILL.md')


def test_sources_never_claim_that_only_light_and_colour_changed():
    """Quick N crops too, so "only light and colour" can be false."""
    for name in ('SKILL.md', 'references/delivery.md'):
        assert not re.search(r'只在原片上调了|only the light and colour of your original', text(name))


def test_failed_or_missing_photos_and_the_receipt_lines():
    page = text('references/delivery.md')
    for line in ('第 2 张这次没修成：（一句原因），所以没有成片。', '可以把这张单独再发一次试试。', '第 2 张没有收到，请再发一次。'):
        assert f'`{line}`' in page
    assert '效果不好的图' not in page
    assert '第三行照导演单记“看点｜风格”' in text('SKILL.md')
    for name in ('SKILL.md', 'references/delivery.md'):      # photo 3 must not be called photo 2 when photo 2 failed
        assert '按用户发图的顺序编号，没修成的也占号' in text(name)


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
    read = part(new).replace('回执标签为 `', '标签写 `')
    for added in ADDED:                                   # the only additions, agreed in the 2026-12-26 design
        assert read.count(added) == 1, added
        read = read.replace(added, '')
    for was, now in ROUTE:
        assert read.count(now) == 1, now
        read = read.replace(now, was)
    results = '- `DELIVER_G_DIRECT`：交付。'                 # the list of results after it is the new route's
    assert read[:read.index('- `DELIVER_LOOK (…)`')] == part(old)[:part(old).index(results)]
    assert read[read.index('同一批里如果有一张'):] == part(old)[part(old).index('同一批里如果有一张'):]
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


START = {
    'README.zh-CN.md': '按附件里的 Photographic Studio 修这张照片',
    'README.zh-TW.md': '按附件裡的 Photographic Studio 修這張照片',
    'README.md': 'Fix this photo with the attached Photographic Studio',
}


@pytest.mark.parametrize('name', START)
def test_readme_has_no_version_badge_or_retired_wording(name):
    page = (ROOT / name).read_text(encoding='utf-8')
    badges = re.findall(r'<img src="https://img\.shields\.io/badge/([^"]+)" alt="([^"]+)"', page)
    assert badges and not [badge for badge in badges if re.search(r'version|engine|\d+\.\d+', ' '.join(badge))]
    assert not re.search(r'四条硬伤|四條硬傷|four[- ](?:hard[- ])?flaw|未做确定性检查|未做確定性檢查|no deterministic checks', page)
    assert page.count(f'`{START[name]}`') == 2      # quick start and "Option 1"


def test_diagrams_name_the_current_check():
    for name, words in (('pipeline.svg', 'broken-structure check'), ('pipeline.zh-CN.svg', '查结构画崩'),
                        ('pipeline.zh-TW.svg', '查結構畫崩')):
        page = (ROOT / 'docs' / 'images' / name).read_text(encoding='utf-8')
        assert words in page and not re.search('硬伤|硬傷|hard-flaw', page)


def test_pages_agree_that_report_only_checks_go_to_the_receipt():
    for name in START:
        page = (ROOT / name).read_text(encoding='utf-8')
        assert not re.search(r'再看一眼，再交付|agent 再看一眼|look at that spot|looks again|G 中[间間]稿[长長]按|long-press', page)
        assert not re.search(r'第 1 [张張] G 稿[时時]判[断斷]|decided on the first draft', page)
    for name in ('pipeline.svg', 'pipeline.zh-CN.svg', 'pipeline.zh-TW.svg'):
        assert not re.search(r'看[点點] ｜|point \| style', (ROOT / 'docs' / 'images' / name).read_text(encoding='utf-8'))
