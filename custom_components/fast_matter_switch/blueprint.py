# SPDX-License-Identifier: GPL-3.0-or-later
"""Puts the integration's blueprints where Home Assistant looks for them, and keeps them up to date.

A custom integration cannot hand Home Assistant a blueprint; the blueprint has to be a file in
``<config>/blueprints/automation/<folder>/``. The files are shipped inside this package (``blueprints/automation/fast_matter_switch/``)
and copied there each time the integration is set up. The target is the one fixed folder and the names are the shipped files' own
names, so nothing a user or a device reports reaches a path. A file that already matches is left alone; one that differs (an
older version, or an edit) is replaced, which is how an update reaches the installed copy: the blueprint says so in its header.
"""

from __future__ import annotations

import logging
import os
import tempfile
from pathlib import Path

from homeassistant.core import HomeAssistant
from homeassistant.helpers.start import async_at_started

from .const import DOMAIN

_LOGGER = logging.getLogger(__name__)

SOURCE_FOLDER = Path(__file__).parent / "blueprints" / "automation" / DOMAIN


def _install(source: Path, target: Path) -> list[str]:
    """Copies the shipped blueprints into ``target``; returns the names of the installed files that were replaced."""
    target.mkdir(parents=True, exist_ok=True)
    replaced: list[str] = []
    for shipped in sorted(source.glob("*.yaml")):
        installed = target / shipped.name
        content = shipped.read_bytes()
        if installed.is_symlink():
            _LOGGER.warning("Not writing the blueprint %s: it is a symbolic link", installed)
            continue
        existed = installed.exists()
        if existed and installed.read_bytes() == content:
            continue
        # Written next to its place and moved into it, so a crash never leaves half a blueprint for Home Assistant to load.
        handle, temporary = tempfile.mkstemp(dir=target, prefix=f".{shipped.name}.", suffix=".tmp")
        try:
            with os.fdopen(handle, "wb") as out:
                out.write(content)
            os.chmod(temporary, 0o644)
            os.replace(temporary, installed)
        except BaseException:
            Path(temporary).unlink(missing_ok=True)
            raise
        if existed:
            replaced.append(shipped.name)
    return replaced


async def async_install_blueprints(hass: HomeAssistant) -> None:
    """Installs the blueprints. A failure is logged and never stops the integration: the blueprint is a convenience."""
    target = Path(hass.config.path("blueprints", "automation", DOMAIN))
    try:
        replaced = await hass.async_add_executor_job(_install, SOURCE_FOLDER, target)
    except OSError as err:
        _LOGGER.error("Could not install the blueprints into %s (%s); the automations that use them keep their installed copy", target, err)
        return
    if replaced:
        _LOGGER.info("Updated the blueprints %s in %s", ", ".join(replaced), target)
        # Automations that use a blueprint read it when they load, so a changed file reaches them with a reload.
        async_at_started(hass, _reload_automations)


async def _reload_automations(hass: HomeAssistant) -> None:
    if hass.services.has_service("automation", "reload"):
        await hass.services.async_call("automation", "reload", blocking=True)
