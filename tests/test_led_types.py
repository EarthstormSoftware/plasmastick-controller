"""The LED types: what's sent to an RGB + warm white strip, and the setting, read from older firmware's too."""
import json

import pytest

import effects
import product
import strip
from base.light import rgb
from base.settings import Settings
from test_product import schema
from warmwhite import GAMMA, WarmWhite

WHITE = rgb(product.WARM_WHITE)


class Leds:
    def __init__(self, n=1):
        self.pixels = [None] * n

    def set_rgb(self, i, r, g, b, w=0):
        assert all(isinstance(v, int) and 0 <= v <= 255 for v in (r, g, b, w)), (r, g, b, w)
        self.pixels[i] = (r, g, b, w)


def sent(colour, white=WHITE):
    leds = Leds()
    WarmWhite(leds, white).set_rgb(0, *colour)
    return leds.pixels[0]


def light_of(value):
    return (value / 255) ** GAMMA


@pytest.mark.parametrize('share', [1.0, 0.7, 0.3])
def test_the_whites_own_colour_uses_only_the_white_led(share):
    r, g, b, w = sent(tuple(int(c * share + 0.5) for c in WHITE))
    assert abs(w - 255 * share) <= 3
    assert light_of(max(r, g, b)) < 0.01  # at most what rounding leaves over


@pytest.mark.parametrize('colour', [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 0, 255), (0, 0, 0)])
def test_a_colour_with_a_channel_off_leaves_the_white_off(colour):
    assert sent(colour) == colour + (0,)


@pytest.mark.parametrize('colour', [(255, 255, 255), (253, 233, 146), (180, 200, 255), (255, 120, 80), (90, 90, 90)])
def test_the_white_and_the_rest_add_up_to_the_colour_asked_for(colour):
    r, g, b, w = sent(colour)
    assert w > 0
    for asked, channel, white in zip(colour, (r, g, b), WHITE):
        assert abs(light_of(channel) + light_of(w) * light_of(white) - light_of(asked)) < 0.02


def test_every_value_stays_in_range_for_any_white():
    for white in (WHITE, (255, 255, 255), (255, 0, 0), (0, 0, 0), (1, 2, 3)):
        for v in range(0, 256, 5):
            for colour in ((v, 255, 255), (255, v, 128), (7, 200, v), (v, v, v)):
                sent(colour, white)


def test_only_an_rgbww_strip_uses_its_white_led():
    assert not isinstance(strip.Strip(2, 'RGB').strip, WarmWhite)
    assert not isinstance(strip.Strip(2, 'RGBW').strip, WarmWhite)
    s = strip.Strip(2, 'RGBWW', WHITE)
    s.paint(WHITE, 1.0)
    assert all(p[3] == 255 for p in s.strip.strip.pixels)


@pytest.mark.parametrize('name', sorted(effects.EFFECTS))
def test_the_animations_draw_on_a_warm_white_strip(name):
    leds = Leds(20)
    effect = effects.EFFECTS[name](20, 'horizontal', False)
    for _ in range(5):
        effect.frame(WarmWhite(leds, WHITE), 1.0)
    assert None not in leds.pixels


@pytest.mark.parametrize('stored, expected', [
    ({}, 'RGB'), ({'device_led_rgbw': False}, 'RGB'), ({'device_led_rgbw': True}, 'RGBW'),
    ({'device_led_rgbw': True, 'device_led_type': 'RGBWW'}, 'RGBWW'),
])
def test_the_type_is_read_from_older_firmwares_setting_too(tmp_path, stored, expected):
    path = tmp_path / 'config.json'
    path.write_text(json.dumps({'device': stored}))
    assert Settings(str(path), schema(), codec=product.Codec).get('device', 'device_led_type') == expected


@pytest.mark.parametrize('led_type, rgbw', [('RGB', False), ('RGBW', True), ('RGBWW', True)])
def test_a_saved_config_still_says_whether_the_strip_is_rgbw(tmp_path, led_type, rgbw):
    path = tmp_path / 'config.json'
    s = Settings(str(path), schema(), codec=product.Codec)
    assert s.update({'device': {'device_led_type': led_type, 'device_led_count': 20}})[0] is None
    assert json.loads(path.read_text())['device']['device_led_rgbw'] is rgbw


@pytest.mark.parametrize('value', ['white', '#12345', 5])
def test_the_white_colour_must_be_a_colour(tmp_path, value):
    s = Settings(str(tmp_path / 'config.json'), schema(), codec=product.Codec)
    assert s.update({'device': {'device_led_white': value}})[0] is not None
