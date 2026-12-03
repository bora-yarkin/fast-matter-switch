# SPDX-License-Identifier: GPL-3.0-or-later
"""The integration puts its blueprint into the configuration's blueprints folder and keeps it current."""

from __future__ import annotations

import logging
import stat
from pathlib import Path

from homeassistant.components.automation import DOMAIN as AUTOMATION
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import MockConfigEntry, async_mock_service

from custom_components.fast_matter_switch.blueprint import SOURCE_FOLDER
from custom_components.fast_matter_switch.const import DOMAIN

SHIPPED = SOURCE_FOLDER / "matter_dimmer.yaml"


def installed(hass: HomeAssistant) -> Path:
    return Path(hass.config.path("blueprints", "automation", DOMAIN, "matter_dimmer.yaml"))


async def test_setting_the_integration_up_installs_the_blueprint_and_leaves_nothing_else_behind(hass: HomeAssistant, set_up):
    assert not installed(hass).exists()
    await set_up()
    assert installed(hass).read_bytes() == SHIPPED.read_bytes()
    assert stat.S_IMODE(installed(hass).stat().st_mode) == 0o644
    assert [p.name for p in installed(hass).parent.iterdir()] == ["matter_dimmer.yaml"]


async def test_the_installed_blueprint_is_one_home_assistant_accepts(hass: HomeAssistant, set_up):
    await set_up()
    assert await async_setup_component(hass, AUTOMATION, {})
    blueprint = await hass.data["blueprint"][AUTOMATION].async_get_blueprint(f"{DOMAIN}/matter_dimmer.yaml")
    assert blueprint.name == "Matter dimmer, dial or scroll wheel"
    assert {"remote", "notch_counter", "idle_seconds", "lights_1", "up_3", "long_press_actions_3"} <= set(blueprint.inputs)


async def test_a_blueprint_that_is_already_current_is_not_written_again(hass: HomeAssistant, set_up):
    entry = await set_up()
    first = installed(hass).stat()
    reloads = async_mock_service(hass, AUTOMATION, "reload")
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    again = installed(hass).stat()
    assert (again.st_ino, again.st_mtime_ns) == (first.st_ino, first.st_mtime_ns)
    assert reloads == []


async def test_a_blueprint_that_differs_is_replaced_and_the_automations_reload_once(hass: HomeAssistant, set_up):
    entry = await set_up()
    installed(hass).write_text("blueprint: an older version\n", encoding="utf-8")
    reloads = async_mock_service(hass, AUTOMATION, "reload")
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert installed(hass).read_bytes() == SHIPPED.read_bytes()
    assert len(reloads) == 1


async def test_a_symbolic_link_is_never_written_through(hass: HomeAssistant, matter_entry, caplog):
    elsewhere = Path(hass.config.path("somewhere_else.yaml"))
    elsewhere.write_text("keep me\n", encoding="utf-8")
    installed(hass).parent.mkdir(parents=True)
    installed(hass).symlink_to(elsewhere)
    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)
    with caplog.at_level(logging.WARNING):
        assert await hass.config_entries.async_setup(entry.entry_id)
    assert elsewhere.read_text(encoding="utf-8") == "keep me\n"
    assert "symbolic link" in caplog.text
    await hass.config_entries.async_unload(entry.entry_id)


async def test_a_blueprint_that_cannot_be_installed_is_logged_and_does_not_stop_the_integration(hass: HomeAssistant, matter_entry, caplog):
    # A file stands where the folder should be.
    blocked = Path(hass.config.path("blueprints", "automation", DOMAIN))
    blocked.parent.mkdir(parents=True)
    blocked.write_text("not a folder\n", encoding="utf-8")
    entry = MockConfigEntry(domain=DOMAIN, data={})
    entry.add_to_hass(hass)
    with caplog.at_level(logging.ERROR):
        assert await hass.config_entries.async_setup(entry.entry_id)
    assert "Could not install the blueprints" in caplog.text
    assert entry.state.value == "loaded"
    await hass.config_entries.async_unload(entry.entry_id)


async def test_the_shipped_blueprint_is_the_only_copy_in_the_repository():
    """One source of truth: the blueprint lives in the integration's package and nowhere else in the repository."""
    root = SOURCE_FOLDER.parents[3]
    found = [p for p in root.parent.parent.rglob("matter_dimmer.yaml") if ".venv" not in p.parts]
    assert found == [SHIPPED]
