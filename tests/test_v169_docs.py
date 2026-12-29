"""v1.6.9 wording: the reading pages no longer name old tools. The G prompt is v1.6.8's
(test_v168_docs.py compares it word for word)."""
import re

from conftest import PKG

# the one change v1.6.9 makes to step 1 to 4 of SKILL.md: (v1.6.8, v1.6.9)
CHANGES = [
    ('这三份里提到的 `clarity`、`regions`、“局部反差带出纹理”、N 参数等属于旧路线，**忽略**；动作仍然只写光和色。读完写三样', '读完写三样'),
]
CHANGED_PAGES = {'references/' + name for name in (
    'story_style.md', 'craft_reading.md', 'physics.md', 'genres/garden.md', 'genres/landscape.md')}


def before_v169(page):
    for old, new in CHANGES:
        assert page.count(new) == 1, new
        page = page.replace(new, old)
    return page


def text(name):
    return (PKG / name).read_text(encoding='utf-8')


def test_the_reading_pages_name_no_tool_or_number_of_the_old_route():
    for page in sorted((PKG / 'references').rglob('*.md')):
        found = re.findall(r'处方表|clarity|grade\.py|局部反差|N 参数|`regions`|only_L|tone_split', page.read_text(encoding='utf-8'))
        assert found == [], page.name


def test_the_reading_pages_do_not_ask_for_dimming_sunlit_places():
    assert '阳光照到的景物不压暗' in text('references/craft_reading.md')
    assert '照到光的地面保持原片的亮' in text('references/genres/landscape.md')
    assert '照到光的地方不压暗' in text('references/physics.md')
