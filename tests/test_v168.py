"""v1.6.8: colour tags are read (Display P3 -> sRGB); an sRGB tag changes nothing, and quick N
still delivers the v1.6.7 pixels."""
import json
import subprocess
import sys

import numpy as np
from PIL import Image, ImageOps
import pytest

from conftest import ROOT, run_tool
from ps_common import load_rgb
from test_v165 import run_pipeline
from test_v167 import baseline_v167, save_untagged, standard_srgb  # noqa: F401  (baseline_v167 is a fixture)

FIXTURES = ROOT / 'tests' / 'fixtures'
P3 = [FIXTURES / 'real' / '03_canal.jpg', FIXTURES / 'real' / '01_building.png',
      FIXTURES / 'real_g' / 'b2_01' / 'original.jpeg', FIXTURES / 'improve' / '10_cafe_counter.jpg']
UNCHANGED = {'untagged': ('b2_07',), 'srgb': ('b1_03', 'b1_05')}
ROUTES = {
    'g-direct': ({}, ['--g-direct', '--g-draw=1'], 'DELIVER_LOOK (main route)'),
    # keep boxes over 40 % of the frame send any photo to "original pixels + G light and colour"
    'look': ({'keep': [{'what': 'test', 'box': [0, 0, .8, .8], 'mode': 'content'}]},
             ['--g-direct', '--g-draw=1'], 'DELIVER_LOOK'),
    'quick-n': ({}, ['--quick-n'], 'DELIVER_QUICK_N'),
}


def pixels(path):
    with Image.open(path) as image:
        return np.asarray(image.convert('RGB'))


def deliver(tmp_path, name, route, source, draft):
    values, options, verdict = ROUTES[route]
    params, out = tmp_path / 'params.json', tmp_path / f'{name}.png'
    params.write_text(json.dumps(values))
    result = run_pipeline(source, draft, params, out, tmp_path / 'r.json', *options)
    assert result['verdict'].startswith(verdict), result['verdict']
    return pixels(out)


def quick_n_v167(tmp_path, baseline, source, draft):
    (tmp_path / 'params.json').write_text('{}')
    subprocess.run([sys.executable, '-B', str(baseline), *map(str, (source, draft, tmp_path / 'params.json', tmp_path / 'old.png')),
                    '--quick-n'], capture_output=True, text=True, check=True)
    return pixels(tmp_path / 'old.png')


@pytest.mark.parametrize('route', ROUTES)
@pytest.mark.parametrize('tag,case', [(tag, case) for tag, cases in UNCHANGED.items() for case in cases])
def test_an_srgb_tag_changes_nothing_and_quick_n_keeps_v167_pixels(tmp_path, baseline_v167, route, tag, case):  # noqa: F811
    folder = FIXTURES / 'real_g' / case
    source = folder / 'original.jpeg'
    assert bool(Image.open(source).info.get('icc_profile')) == (tag == 'srgb')
    final = deliver(tmp_path, 'final', route, source, folder / 'g.png')
    untagged = save_untagged(ImageOps.exif_transpose(Image.open(source)).convert('RGB'), tmp_path / 'untagged.png')
    assert np.array_equal(final, deliver(tmp_path, 'plain', route, untagged, folder / 'g.png'))
    if route == 'quick-n':
        assert np.array_equal(final, quick_n_v167(tmp_path, baseline_v167, source, folder / 'g.png'))


@pytest.mark.parametrize('route', ROUTES)
def test_p3_photo_equals_the_converted_original(tmp_path, baseline_v167, route):  # noqa: F811
    folder = FIXTURES / 'real_g' / 'b2_02'
    source = folder / 'original.jpeg'
    converted = save_untagged(standard_srgb(source), tmp_path / 'converted.png')
    assert not np.array_equal(pixels(source), pixels(converted))
    final = deliver(tmp_path, 'final', route, source, folder / 'g.png')
    assert np.array_equal(final, deliver(tmp_path, 'plain', route, converted, folder / 'g.png'))
    if route == 'quick-n':
        assert np.array_equal(final, quick_n_v167(tmp_path, baseline_v167, converted, folder / 'g.png'))


@pytest.mark.parametrize('source', P3, ids=lambda p: p.parent.name + '-' + p.stem)
def test_p3_reads_as_the_standard_conversion(tmp_path, source):
    expected = np.asarray(standard_srgb(source))
    assert not np.array_equal(expected, pixels(source))
    assert np.array_equal(np.uint8(np.rint(load_rgb(source) * 255)), expected)

    delivered, reference = tmp_path / 'delivered.jpg', tmp_path / 'reference.jpg'
    process = run_tool('to_jpeg.py', source, delivered)
    assert process.returncode == 0, process.stderr
    Image.fromarray(expected).save(reference, 'JPEG', quality=95, subsampling=0, optimize=True)
    assert np.array_equal(pixels(delivered), pixels(reference))
    assert not Image.open(delivered).info.get('icc_profile')      # untagged = sRGB; a stale P3 tag would shift it again


def rotated(path, profile):
    """A photo whose EXIF orientation is 6 (rotate 90), with the given colour tag."""
    base = np.zeros((40, 64, 3), np.uint8)
    base[:, :32], base[:, 32:] = (200, 90, 40), (40, 160, 90)
    image = Image.fromarray(base)
    exif = Image.Exif()
    exif[274] = 6
    image.save(path, exif=exif, **({'icc_profile': profile} if profile else {}))
    return path


def test_orientation_is_applied_before_and_with_the_conversion(tmp_path):
    p3 = Image.open(P3[0]).info['icc_profile']
    plain, tagged = rotated(tmp_path / 'plain.png', None), rotated(tmp_path / 'p3.png', p3)
    assert load_rgb(plain).shape == load_rgb(tagged).shape == (64, 40, 3)
    assert np.array_equal(np.uint8(np.rint(load_rgb(tagged) * 255)), np.asarray(standard_srgb(tagged)))


@pytest.mark.parametrize('profile', [b'not a colour profile', b'\0' * 200], ids=['text', 'zeros'])
def test_broken_colour_tag_still_delivers_as_before(tmp_path, profile):
    folder = FIXTURES / 'real_g' / 'b1_02'
    broken = tmp_path / 'broken.png'
    upright = ImageOps.exif_transpose(Image.open(folder / 'original.jpeg')).convert('RGB')
    upright.save(broken, icc_profile=profile)
    assert np.array_equal(load_rgb(broken), load_rgb(folder / 'original.jpeg'))
    params = tmp_path / 'p.json'
    params.write_text(json.dumps({'keep': [{'what': 'x', 'box': [.2, .2, .4, .4], 'mode': 'content'}]}))
    preview = run_tool('keep_preview.py', broken, params, tmp_path / 'preview.png')
    assert preview.returncode == 0, preview.stderr
    delivered = run_tool('to_jpeg.py', broken, tmp_path / 'b.jpg')
    assert delivered.returncode == 0, delivered.stderr
    params.write_text('{}')
    result = run_pipeline(broken, broken, params, tmp_path / 'q.png', tmp_path / 'q.json', '--quick-n')
    assert result['verdict'] == 'DELIVER_QUICK_N' and (tmp_path / 'q.png').is_file()


def test_missing_colour_module_reads_as_before(tmp_path, monkeypatch):
    import PIL
    expected = pixels(P3[0]).astype(np.float32) / 255
    monkeypatch.setitem(sys.modules, 'PIL.ImageCms', None)
    monkeypatch.delattr(PIL, 'ImageCms', raising=False)
    assert np.array_equal(load_rgb(P3[0]), expected)


def test_keep_preview_shows_converted_colours(tmp_path):
    source = P3[0]
    params = tmp_path / 'p.json'
    params.write_text('{"keep": []}')
    outs = []
    for name, path in (('p3', source), ('converted', save_untagged(standard_srgb(source), tmp_path / 'c.png'))):
        outs.append(tmp_path / f'{name}_preview.png')
        assert run_tool('keep_preview.py', path, params, outs[-1]).returncode == 0
    assert np.array_equal(pixels(outs[0]), pixels(outs[1]))
