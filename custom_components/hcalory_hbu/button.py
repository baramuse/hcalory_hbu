"""Buttons."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import HcaloryConfigEntry
from .entity import HcaloryEntity
from .heater import HcaloryNotConnected


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HcaloryConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities([HcaloryPlateauButton(entry)])


class HcaloryPlateauButton(HcaloryEntity, ButtonEntity):
    """Same as tapping "High Plateau" in the app: next altitude level."""

    _attr_name = "High plateau next level"
    _attr_icon = "mdi:image-filter-hdr"

    def __init__(self, entry: HcaloryConfigEntry) -> None:
        super().__init__(entry, "plateau_press")

    async def async_press(self) -> None:
        try:
            await self._heater.press_plateau()
        except HcaloryNotConnected as err:
            raise HomeAssistantError(str(err)) from err
