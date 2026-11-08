"""PlasmaStick on App Base: the same topics and Home Assistant light as 1.4 (ha_v1.json is what 1.4.2 published for
a device called pumpkin in the group porch), so Home Assistant carries on; its state and group in App Base 1.0's
snake_case, on home/group; config.json in 1.4's layout; and the button."""
import json
import os

import product
from base import discovery, lightmqtt, mqtt, pico
from base.light import Light, LIGHT_SETTINGS
from base.schedule import schedule_settings
from base.settings import Settings, BASE_SETTINGS, merge

HERE = os.path.dirname(os.path.abspath(__file__))
MODES = ('Colour',) + product.MODE_ORDER


def v1():
    with open(os.path.join(HERE, 'ha_v1.json'), encoding='utf-8') as f:
        return json.load(f)


def topics():
    # 1.4's topic base, which a device that has saved its settings keeps (new ones start on home/device/{name})
    return mqtt.topics('pumpkin', '/home/device/{name}', light=True, sensors=pico.SENSORS, group='porch')


def test_every_topic_1_4_used_is_still_used_but_the_group():
    old = dict(v1()['topics'])
    assert old.pop('group') == 'plasmastick/group/porch'
    assert set(old.values()) <= set(topics().values())
    assert topics()['group'] == 'home/group/porch'


def snake_case(state):
    """1.4's state as App Base 1.0 has it: the same, in snake_case."""
    names = {'State': 'state', 'Mode': 'mode', 'ModeParameters': 'parameters', 'Brightness': 'brightness'}
    state = {names[k]: v for k, v in state.items()}
    state['parameters'] = {k.lower(): v for k, v in state['parameters'].items()}
    return state


def test_the_light_entity_is_1_4s():
    config = json.loads(discovery.light('pumpkin', topics(), product, MODES))
    old = v1()['ha_light']
    config['device']['sw_version'] = old['device']['sw_version']
    assert config == old


def test_the_sensor_entities_keep_their_ids_and_topics():
    t = topics()
    for key in pico.SENSORS:
        config, old = json.loads(discovery.sensor('pumpkin', t, product, key)), v1()['ha_sensor_' + key]
        # 1.4 gave these only the device's identifiers; the base gives the whole device, the same one
        assert config.pop('device')['identifiers'] == old.pop('device')['identifiers']
        assert config == old, key


class Output:
    count = 10
    strip = None

    def paint(self, colour, level):
        pass

    def clear(self):
        pass


def light(tmp_path):
    s = Settings(str(tmp_path / 'config.json'), merge(LIGHT_SETTINGS, schedule_settings(MODES), product.SETTINGS))
    return Light(Output(), s, product.LIGHT_MODES, product, product.MIN_LEVEL)


def test_the_states_are_1_4s_in_snake_case(tmp_path):
    lt = light(tmp_path)
    for name, change in (('colour', {'on': True, 'mode': 'Colour', 'parameters': {'colour': '#ff8000'}, 'brightness': 40}),
                         ('kelvin', {'on': True, 'mode': 'Colour', 'parameters': {'kelvin': 2700}, 'brightness': 40}),
                         ('rainbows', {'on': False, 'mode': 'Rainbows', 'brightness': 66})):
        assert lt.set(**change) is None
        state = lt.state()
        assert state == snake_case(v1()['state_' + name]), name
        assert json.loads(lightmqtt.ha_state_payload(state)) == v1()['ha_state_' + name], name


V1_CONFIG = {
    'device': {'device_name': '', 'device_led_count': 49, 'device_led_rgbw': False, 'default_mode': 'Rainbows',
               'mode_parameters': {'Colour': '#FFB46B'}, 'default_state': True, 'default_brightness': 40,
               'led_layout': 'vertical', 'led_reverse': True, 'christmas_style': 'Fade', 'transition_ms': 800,
               'effect_speed': 7, 'latitude': 51.5, 'longitude': -0.1,
               'schedule': [{'days': [0, 1, 2, 3, 4], 'at': 'sunset', 'offset': -15, 'action': 'on',
                             'mode': 'Christmas', 'brightness': 60}],
               'cheerlights_url': product.CHEERLIGHTS_URL, 'cheerlights_update_interval': 120},
    'mqtt': {'enabled': True, 'group': 'porch', 'group_brightness': False},
}


def schema():
    return merge(BASE_SETTINGS, mqtt.MQTT_SETTINGS, LIGHT_SETTINGS, schedule_settings(MODES),
                 lightmqtt.LIGHT_MQTT_SETTINGS, product.SETTINGS)


def test_a_1_4_config_is_read_and_kept_in_its_layout(tmp_path):
    path = tmp_path / 'config.json'
    path.write_text(json.dumps(V1_CONFIG))
    s = Settings(str(path), schema(), codec=product.Codec)
    assert s.get('device', 'default_mode') == 'Rainbows' and s.get('device', 'default_colour') == '#FFB46B'
    assert s.get('device', 'power_on') == 'restore'  # from 1.4's default_state
    assert s.get('schedule', 'events') == V1_CONFIG['device']['schedule']
    assert (s.get('schedule', 'latitude'), s.get('schedule', 'longitude')) == (51.5, -0.1)
    assert s.get('device', 'led_layout') == 'vertical' and s.get('mqtt', 'group_brightness') is False
    s.update({'device': {'default_brightness': 50}})
    saved = json.loads(path.read_text())
    assert 'schedule' not in saved  # back where 1.4 keeps it
    assert saved['device']['schedule'] == V1_CONFIG['device']['schedule']
    assert saved['device']['latitude'] == 51.5 and saved['device']['mode_parameters'] == {'Colour': '#FFB46B'}
    assert saved['device']['default_brightness'] == 50


def test_the_defaults_are_1_4s(tmp_path):
    s = Settings(str(tmp_path / 'config.json'), schema(), codec=product.Codec)
    assert s.get('device', 'power_on') == 'restore' and s.get('device', 'device_led_count') == 10
    assert s.get('device', 'cheerlights_update_interval') == 60


def test_the_button_short_long_and_debounced():
    import button
    b = button.Button.__new__(button.Button)
    b.pressed, b.pressed_at, b.long_done, b.last_raw, b.last_edge = False, 0, False, False, 0
    events = []
    for ms, raw in ((0, True), (10, False), (20, True), (100, True), (300, False), (400, False)):
        events.append(b.update(raw, ms))
    assert events.count('short') == 1 and 'long' not in events
    events = [b.update(raw, ms) for ms, raw in ((1000, True), (1100, True), (1900, True), (2000, False), (2100, False))]
    assert events.count('long') == 1 and 'short' not in events


class _Light:
    def __init__(self, mode):
        self.mode = mode


class _Wake:
    def __init__(self):
        self.woken = 0

    def set(self):
        self.woken += 1


def test_effects_are_let_go_when_no_animation_needs_them():
    import sys
    import effects  # noqa: F401 (loaded, as an animation would)
    wake = _Wake()
    product._changed(_Light('Rainbows'), wake)
    assert 'effects' in sys.modules
    for mode in ('Colour', 'CheerLights'):
        import effects  # noqa: F401,F811
        product._changed(_Light(mode), wake)
        assert 'effects' not in sys.modules
    assert wake.woken == 3  # each change wakes the CheerLights task
