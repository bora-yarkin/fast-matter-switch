# SPDX-License-Identifier: GPL-3.0-or-later
"""The BILRESA scroll wheel blueprint, run by Home Assistant's own automation engine on the events the relay fires."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.automation import DOMAIN as AUTOMATION
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import async_mock_service

from custom_components.fast_matter_switch.const import EVENT_NAME

BLUEPRINT = (
    Path(__file__).resolve().parent.parent
    / "custom_components"
    / "fast_matter_switch"
    / "blueprints"
    / "automation"
    / "fast_matter_switch"
    / "matter_dimmer.yaml"
)
WHEEL = "wheel-device"
LIGHT = "light.desk"

# Endpoints of the three groups: turn clockwise, turn counter-clockwise, press.
CLOCKWISE, COUNTER, PRESS = 0, 1, 2


def endpoint(group: int, role: int) -> int:
    return 3 * (group - 1) + role + 1


async def setup_wheel(hass: HomeAssistant, **overrides):
    """Installs the blueprint and one automation from it that drives LIGHT with the three groups of the task the blueprint was written for."""
    target = Path(hass.config.path("blueprints/automation/fast_matter_switch/matter_dimmer.yaml"))
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(BLUEPRINT.read_text(encoding="utf-8"), encoding="utf-8")
    inputs = {
        "remote": WHEEL,
        "notch_counter": "input_text.progress",
        "lights_1": [LIGHT],
        "turn_1": "brightness",
        "step_1": 5,
        "press_1": "toggle",
        "lights_2": [LIGHT],
        "turn_2": "color_temp",
        "step_2": 100,
        "press_2": "reset_kelvin",
        "reset_kelvin_2": 2700,
        "lights_3": [LIGHT],
        "turn_3": "color",
        "step_3": 15,
        "press_3": "reset_color",
        "reset_color_3": [64, 224, 208],
        **overrides,
    }
    assert await async_setup_component(hass, "input_text", {"input_text": {"progress": {"min": 0, "max": 100}}})
    assert await async_setup_component(
        hass,
        AUTOMATION,
        {
            AUTOMATION: [
                {
                    "id": "wheel",
                    "alias": "wheel",
                    "use_blueprint": {"path": "fast_matter_switch/matter_dimmer.yaml", "input": inputs},
                }
            ]
        },
    )
    await hass.async_block_till_done()
    return async_mock_service(hass, "light", "turn_on"), async_mock_service(hass, "light", "turn_off")


async def fire(
    hass: HomeAssistant,
    group: int,
    role: int,
    event_type: str,
    *,
    endpoint_id: int | None = None,
    presses: int | None = None,
    fast: str | None = None,
    device: str = WHEEL,
):
    data = {
        "event_type": event_type,
        "device_id": device,
        "endpoint_id": endpoint(group, role) if endpoint_id is None else endpoint_id,
        "node_id": 119,
    }
    if presses is not None:
        data["presses"] = presses
    if fast is not None:
        data["fast_event_type"] = fast
    hass.bus.async_fire(EVENT_NAME, data)
    await hass.async_block_till_done()


def light(hass: HomeAssistant, state: str = "on", **attributes) -> None:
    hass.states.async_set(LIGHT, state, attributes)


def values(calls, key):
    return [c.data[key] for c in calls]


async def test_every_notch_acts_as_it_arrives_and_the_wheels_extra_count_is_added_once(hass: HomeAssistant):
    """The events of a real fast turn (recorded on a BILRESA): five first touches, the running totals 3, 5, 7, 8 and the final 8."""
    turn_on, _ = await setup_wheel(hass)
    light(hass, brightness=128)  # 50 %
    await fire(hass, 1, CLOCKWISE, "initial_press", fast="press")
    assert values(turn_on, "brightness_pct") == [55.2]
    for total in [3, 5, 7, 8]:
        await fire(hass, 1, CLOCKWISE, "initial_press")
        await fire(hass, 1, CLOCKWISE, "multi_press_ongoing", presses=total)
    await fire(hass, 1, CLOCKWISE, "multi_press_complete", presses=8)
    # Eight notches of 5 %, each acted on when its report arrived and none twice; the light never reported a new state.
    assert values(turn_on, "brightness_pct")[-1] == 90.2
    assert values(turn_on, "brightness_pct") == sorted(values(turn_on, "brightness_pct"))
    assert len(set(values(turn_on, "brightness_pct"))) == len(values(turn_on, "brightness_pct"))


async def test_a_light_that_reports_its_state_late_cannot_make_a_turn_step_back(hass: HomeAssistant):
    """The knob that went down while turning up: a step worked out from a stale state starts from an old value."""
    turn_on, _ = await setup_wheel(hass)
    light(hass, brightness=128)
    await fire(hass, 1, CLOCKWISE, "initial_press", fast="press")
    light(hass, brightness=128)  # the light still reports the old value
    await fire(hass, 1, CLOCKWISE, "initial_press")
    light(hass, brightness=140)  # and then a value in between
    await fire(hass, 1, CLOCKWISE, "initial_press")
    assert values(turn_on, "brightness_pct") == [55.2, 60.2, 65.2]


async def test_a_single_notch_acts_once(hass: HomeAssistant):
    turn_on, _ = await setup_wheel(hass)
    light(hass, brightness=128)
    await fire(hass, 1, CLOCKWISE, "initial_press", fast="press")
    await fire(hass, 1, CLOCKWISE, "multi_press_complete", presses=1)
    assert values(turn_on, "brightness_pct") == [55.2]


async def test_a_turn_that_starts_right_after_another_continues_from_where_it_left_off(hass: HomeAssistant):
    turn_on, _ = await setup_wheel(hass)
    light(hass, brightness=128)
    await fire(hass, 1, CLOCKWISE, "initial_press", fast="press")
    await fire(hass, 1, CLOCKWISE, "multi_press_complete", presses=1)
    # The second turn's first touch follows within the integration's 0.8 s rule, so it has no fast type.
    await fire(hass, 1, CLOCKWISE, "initial_press")
    await fire(hass, 1, CLOCKWISE, "multi_press_complete", presses=1)
    assert values(turn_on, "brightness_pct") == [55.2, 60.2]


async def test_a_turn_after_two_idle_seconds_starts_from_the_light_as_it_reports_itself(hass: HomeAssistant, freezer):
    turn_on, _ = await setup_wheel(hass)
    light(hass, brightness=128)
    await fire(hass, 1, CLOCKWISE, "initial_press", fast="press")
    await fire(hass, 1, CLOCKWISE, "multi_press_complete", presses=1)
    freezer.tick(3)
    light(hass, brightness=26)  # someone dimmed the light in the meantime: about 10 %
    await fire(hass, 1, CLOCKWISE, "initial_press", fast="press")
    assert values(turn_on, "brightness_pct")[-1] == 15.2


async def test_a_counter_left_by_a_lost_final_report_is_not_trusted_after_two_seconds(hass: HomeAssistant, freezer):
    turn_on, _ = await setup_wheel(hass)
    light(hass, brightness=128)
    await fire(hass, 1, CLOCKWISE, "initial_press", fast="press")
    await fire(hass, 1, CLOCKWISE, "initial_press")  # two notches acted on, the final report never arrives
    freezer.tick(3)
    await fire(hass, 1, CLOCKWISE, "initial_press", fast="press")
    await fire(hass, 1, CLOCKWISE, "multi_press_ongoing", presses=3)
    # A new turn: the stale count of 2 is read as 0 and the turn starts from the light again, so the first touch is one notch and the total of 3 adds two.
    assert values(turn_on, "brightness_pct")[2:] == [55.2, 65.2]


async def test_counter_clockwise_dims_and_leaves_a_light_that_is_off_alone(hass: HomeAssistant):
    turn_on, _ = await setup_wheel(hass)
    light(hass, brightness=128)
    await fire(hass, 1, COUNTER, "initial_press", fast="press")
    await fire(hass, 1, COUNTER, "multi_press_complete", presses=3)
    assert values(turn_on, "brightness_pct") == [45.2, 35.2]  # the first touch, then the two notches the total adds
    turn_on.clear()
    light(hass, "off")
    await fire(hass, 1, COUNTER, "initial_press", fast="press")
    assert turn_on == []
    # Turning up switches an off light on at the step.
    await fire(hass, 1, CLOCKWISE, "initial_press", fast="press")
    assert len(turn_on) == 1 and turn_on[0].data["brightness_pct"] > 0


async def test_brightness_stays_between_one_and_a_hundred_percent(hass: HomeAssistant):
    turn_on, _ = await setup_wheel(hass)
    light(hass, brightness=250)
    await fire(hass, 1, CLOCKWISE, "initial_press", fast="press")
    await fire(hass, 1, CLOCKWISE, "multi_press_complete", presses=10)
    assert values(turn_on, "brightness_pct")[-1] == 100.0
    turn_on.clear()
    await fire(hass, 1, COUNTER, "initial_press", fast="press")
    await fire(hass, 1, COUNTER, "multi_press_complete", presses=40)
    assert values(turn_on, "brightness_pct")[-1] == 1.0


async def test_a_press_toggles_and_only_the_first_touch_of_it_counts(hass: HomeAssistant):
    turn_on, turn_off = await setup_wheel(hass)
    light(hass)
    await fire(hass, 1, PRESS, "initial_press", fast="press")
    assert len(turn_off) == 1 and turn_on == []
    light(hass, "off")
    await fire(hass, 1, PRESS, "initial_press", fast="press")
    assert len(turn_off) == 1 and len(turn_on) == 1
    # The second touch of a double press has no fast type, and the total of a press changes nothing.
    await fire(hass, 1, PRESS, "initial_press", fast=None)
    await fire(hass, 1, PRESS, "multi_press_complete", presses=2, fast="double_press")
    assert len(turn_off) == 1 and len(turn_on) == 1


async def test_group_two_turns_the_colour_temperature_within_the_light_limits_and_a_press_resets_it(hass: HomeAssistant):
    turn_on, _ = await setup_wheel(hass)
    light(hass, color_temp_kelvin=3000, min_color_temp_kelvin=2000, max_color_temp_kelvin=6500)
    await fire(hass, 2, CLOCKWISE, "initial_press", fast="press")
    await fire(hass, 2, CLOCKWISE, "initial_press")  # the light has not reported 3100 yet
    assert values(turn_on, "color_temp_kelvin") == [3100, 3200]
    await fire(hass, 2, COUNTER, "initial_press", fast="press")
    await fire(hass, 2, COUNTER, "multi_press_complete", presses=20)
    assert values(turn_on, "color_temp_kelvin")[-1] == 2000
    await fire(hass, 2, PRESS, "initial_press", fast="press")
    assert values(turn_on, "color_temp_kelvin")[-1] == 2700


async def test_group_two_starts_from_the_reset_value_when_the_light_is_not_in_colour_temperature_mode(hass: HomeAssistant):
    turn_on, _ = await setup_wheel(hass)
    light(hass, color_temp_kelvin=None)
    await fire(hass, 2, CLOCKWISE, "initial_press", fast="press")
    assert values(turn_on, "color_temp_kelvin") == [2800]


async def test_group_three_cycles_the_hue_and_a_press_resets_to_turquoise(hass: HomeAssistant):
    turn_on, _ = await setup_wheel(hass)
    light(hass, hs_color=(350.0, 80.0))
    await fire(hass, 3, CLOCKWISE, "initial_press", fast="press")
    await fire(hass, 3, CLOCKWISE, "initial_press")
    assert values(turn_on, "hs_color") == [[5.0, 100], [20.0, 100]]
    await fire(hass, 3, PRESS, "initial_press", fast="press")
    assert turn_on[-1].data["rgb_color"] == [64, 224, 208]


async def test_a_reset_forgets_the_turn_so_the_next_turn_starts_from_the_light(hass: HomeAssistant):
    turn_on, _ = await setup_wheel(hass)
    light(hass, color_temp_kelvin=3000)
    await fire(hass, 2, CLOCKWISE, "initial_press", fast="press")
    await fire(hass, 2, PRESS, "initial_press", fast="press")
    light(hass, color_temp_kelvin=2700)
    await fire(hass, 2, CLOCKWISE, "initial_press", fast="press")
    assert values(turn_on, "color_temp_kelvin") == [3100, 2700, 2800]


async def test_turning_colour_or_temperature_does_not_switch_a_light_that_is_off_on(hass: HomeAssistant):
    turn_on, _ = await setup_wheel(hass)
    light(hass, "off")
    await fire(hass, 2, CLOCKWISE, "initial_press", fast="press")
    await fire(hass, 3, CLOCKWISE, "initial_press", fast="press")
    assert turn_on == []


async def test_a_group_set_to_do_nothing_and_events_of_another_device_do_nothing(hass: HomeAssistant):
    turn_on, turn_off = await setup_wheel(hass, turn_1="none", press_1="none")
    light(hass)
    await fire(hass, 1, CLOCKWISE, "initial_press", fast="press")
    await fire(hass, 1, PRESS, "initial_press", fast="press")
    await fire(hass, 2, CLOCKWISE, "initial_press", fast="press", device="another-device")
    assert turn_on == [] and turn_off == []


async def test_a_group_with_no_lights_is_ignored(hass: HomeAssistant):
    turn_on, turn_off = await setup_wheel(hass, lights_1=[])
    light(hass)
    await fire(hass, 1, CLOCKWISE, "initial_press", fast="press")
    await fire(hass, 1, PRESS, "initial_press", fast="press")
    assert turn_on == [] and turn_off == []


async def test_the_buttons_of_a_group_are_configurable_and_a_button_of_none_is_left_out(hass: HomeAssistant):
    """A switch whose up, down and press buttons are numbered 7, 2 and 5, and a group with no down button."""
    turn_on, _ = await setup_wheel(hass, up_1=7, down_1=0, press_button_1=5, up_2=2, down_2=0, press_button_2=0)
    light(hass, brightness=128)
    await fire(hass, 1, CLOCKWISE, "initial_press", fast="press", endpoint_id=7)
    assert values(turn_on, "brightness_pct") == [55.2]
    # Button 1 is no button of any group now, and button 2 is group 2's up button: it raises the colour temperature.
    await fire(hass, 1, CLOCKWISE, "initial_press", fast="press", endpoint_id=1)
    assert len(turn_on) == 1
    light(hass, color_temp_kelvin=3000)
    await fire(hass, 2, CLOCKWISE, "initial_press", fast="press", endpoint_id=2)
    assert turn_on[-1].data["color_temp_kelvin"] == 3100
    # Button 0 never matches: an event from endpoint 0 is not a press of "none".
    await fire(hass, 1, CLOCKWISE, "initial_press", fast="press", endpoint_id=0)
    assert len(turn_on) == 2


async def test_a_double_and_a_long_press_run_the_actions_of_their_group(hass: HomeAssistant):
    doubles = async_mock_service(hass, "test", "double")
    longs = async_mock_service(hass, "test", "long")
    await setup_wheel(
        hass,
        double_press_actions_2=[{"action": "test.double"}],
        long_press_actions_3=[{"action": "test.long", "data": {"which": "three"}}],
    )
    light(hass)
    await fire(hass, 2, PRESS, "initial_press", fast="press")
    await fire(hass, 2, PRESS, "multi_press_complete", presses=2, fast="double_press")
    await fire(hass, 2, PRESS, "long_press", fast="long_press")
    await fire(hass, 3, PRESS, "long_press", fast="long_press")
    await fire(hass, 1, PRESS, "multi_press_complete", presses=2, fast="double_press")
    assert len(doubles) == 1
    assert [c.data for c in longs] == [{"which": "three"}]


async def test_the_seconds_until_a_turn_is_forgotten_are_configurable(hass: HomeAssistant, freezer):
    turn_on, _ = await setup_wheel(hass, idle_seconds=10)
    light(hass, brightness=128)
    await fire(hass, 1, CLOCKWISE, "initial_press", fast="press")
    await fire(hass, 1, CLOCKWISE, "multi_press_complete", presses=1)
    freezer.tick(5)
    await fire(hass, 1, CLOCKWISE, "initial_press", fast="press")
    assert values(turn_on, "brightness_pct") == [55.2, 60.2]


async def test_a_missing_helper_degrades_to_the_light_s_own_state_and_still_acts(hass: HomeAssistant):
    turn_on, _ = await setup_wheel(hass, notch_counter="input_text.does_not_exist")
    light(hass, brightness=128)
    await fire(hass, 1, CLOCKWISE, "initial_press", fast="press")
    await fire(hass, 1, CLOCKWISE, "multi_press_ongoing", presses=3)
    # Without the helper nothing remembers what was acted on, so the total counts all three notches again from the light's own state:
    # a visible fault of the setup, but the wheel still acts.
    assert values(turn_on, "brightness_pct") == [55.2, 65.2]


async def test_a_press_with_no_lights_and_an_event_with_an_unknown_type_do_nothing_and_do_not_fail(hass: HomeAssistant):
    turn_on, turn_off = await setup_wheel(hass)
    light(hass)
    await fire(hass, 1, CLOCKWISE, "short_release")
    await fire(hass, 1, CLOCKWISE, "switch_latched")
    assert turn_on == [] and turn_off == []
