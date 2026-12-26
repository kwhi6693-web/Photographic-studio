"""v1.6.8: the sky step of look_transfer.py (no clouds that only G drew) must not show itself: no edge where the area it
found ends in the middle of the sky, and the photo's own white clouds keep their own colour change."""
import json
from pathlib import Path

import numpy as np
import pytest

from conftest import run_tool
from look_transfer import sky_delta
from ps_common import blur, load_rgb, sky_surfaces, srgb_to_lab

FIXTURES = Path(__file__).resolve().parent / 'fixtures'


def step_across(change, sky, lab):
    """Difference of the change just inside and just outside the area, only where the photo itself has no edge."""
    f, r = sky.astype(np.float32), 6
    inside, outside = blur(f, r), blur(1 - f, r)
    mean = lambda x, w, d: blur(x * w, r) / np.maximum(d, 1e-3)
    pair = lambda x: np.stack([mean(x[..., k], f, inside) - mean(x[..., k], 1 - f, outside) for k in range(3)], -1)
    border = (inside > .3) & (outside > .3) & (np.linalg.norm(pair(lab), axis=-1) < 4)
    assert border.sum() > 500
    return float(np.percentile(np.linalg.norm(pair(change), axis=-1)[border], 95))


def test_no_edge_where_the_area_ends_in_the_middle_of_the_sky():
    lab = srgb_to_lab(load_rgb(FIXTURES / 'improve' / '09_gate_sunset.jpg'))   # only a corner of this sky is found
    sky = sky_surfaces(lab)
    y = np.mgrid[:lab.shape[0], :lab.shape[1]][0] / lab.shape[0]
    delta = np.stack([-26 + 30 * y, 2 + 6 * y, -14 + 20 * y], -1).astype(np.float32)   # a dusk: deeper, bluer at the top
    before = delta.copy()
    sky_delta(lab, delta, sky)
    assert step_across(delta, sky, lab) < 1.5
    assert np.abs(delta - before)[sky].mean() < 1


def test_no_edge_on_a_real_draft(tmp_path):
    case, finals = FIXTURES / 'real_g' / 'b2_08', []                           # a pale painted screen, not a sky
    for name, option in (('with', []), ('without', ['--no-sky-trend'])):
        result = run_tool('look_transfer.py', case / 'original.jpeg', case / 'g.png', tmp_path / f'{name}.png', *option)
        assert json.loads(result.stdout)['verdict'].startswith('DONE')
        finals.append(srgb_to_lab(load_rgb(tmp_path / f'{name}.png')))
    lab = srgb_to_lab(load_rgb(case / 'original.jpeg'))
    assert step_across(finals[0] - finals[1], sky_surfaces(lab), lab) < .8     # what the sky step itself added


def blue_sky(cloudy=True):
    y, x = np.mgrid[:240, :320].astype(np.float32)
    cloud = np.clip(1.6 - np.hypot((x - 90) / 60, (y - 60) / 16), 0, 1)        # soft edges, like a real one
    cloud = cloud * cloud * (3 - 2 * cloud) * cloudy
    lab = np.stack([66 + y / 20 + 20 * cloud, -6 + 5 * cloud, -36 + 28 * cloud], -1)
    lab[160:] = [30, 0, 5]
    return lab.astype(np.float32), y < 160, cloud


def test_white_clouds_in_a_blue_sky_do_not_take_the_blue_of_the_sky():
    lab, sky, cloud = blue_sky()
    delta = np.stack([-13 + 10 * cloud, 5 - 5 * cloud, -9 + 9 * cloud], -1).astype(np.float32)   # G deepens the blue only
    before = delta.copy()
    sky_delta(lab, delta, sky)
    white, blue = cloud > .9, sky & (cloud == 0)
    assert np.abs(delta - before)[white].max() < 2
    assert np.abs(delta - before)[blue].mean() < 1        # the deeper blue is G's light and colour: not held back


def test_thin_clouds_do_not_turn_red_either():
    lab, sky, cloud = blue_sky()
    plain = blue_sky(cloudy=False)[0]
    lab = plain + (lab - plain) * .16                  # a veil: 3 L* and 4 b* from the blue around it
    delta = np.stack([-13 + 1.5 * cloud, 5 - 3 * cloud, -4 + 3 * cloud], -1).astype(np.float32)
    before = delta.copy()
    sky_delta(lab, delta, sky)
    assert np.abs(delta - before)[cloud > .9].max() < .5


def test_each_cloud_of_the_photo_keeps_its_own_change():
    lab, sky, cloud = blue_sky()
    y, x = np.mgrid[:240, :320]
    trail = np.exp(-((y - 120 + x / 8.) / 2.5) ** 2).astype(np.float32) * (x > 200) * sky     # a contrail
    lab += trail[..., None] * [16, 4, 22.4]
    delta = np.zeros_like(lab)                        # G dims the wide cloud with the sky and leaves the contrail white
    delta[..., 0] = -14 - 6 * cloud + 12 * trail
    sky_delta(lab, delta, sky)
    assert delta[..., 0][trail > .9].mean() > -4
    assert delta[..., 0][cloud > .9].mean() < -18


@pytest.mark.parametrize('strength', [12, -12])
def test_clouds_that_only_the_draft_has_are_still_left_out(strength):
    lab, sky, _ = blue_sky(cloudy=False)
    y, x = np.mgrid[:240, :320]
    invented = np.exp(-((x - 230) / 26.) ** 2 - ((y - 90) / 14.) ** 2).astype(np.float32)
    delta = np.zeros_like(lab)
    delta[..., 0] = -8 + strength * invented
    sky_delta(lab, delta, sky)
    assert np.abs(delta[..., 0] + 8)[invented > .5].max() < 2.5
