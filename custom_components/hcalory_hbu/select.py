"""High plateau (altitude) level."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import HcaloryConfigEntry
from .const import PLATEAU_LEVELS
from .entity import HcaloryEntity
from .heater import HcaloryCommandError, HcaloryNotConnected

_OFF = "Off"


def _label(level: int) -> str:
    return _OFF if level == 0 else str(level)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HcaloryConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities([HcaloryPlateauSelect(entry)])


class HcaloryPlateauSelect(HcaloryEntity, SelectEntity):
    """The heater only has a "next level" command, so selecting a level taps
    until the status reports it."""

    _attr_name = "High plateau"
    _attr_icon = "mdi:image-filter-hdr"
    _attr_options = [_label(level) for level in PLATEAU_LEVELS]

    def __init__(self, entry: HcaloryConfigEntry) -> None:
        super().__init__(entry, "plateau_select")

    @property
    def current_option(self) -> str | None:
        status = self.coordinator.data
        if status is None:
            return None
        label = _label(status.plateau_level)
        return label if label in self._attr_options else None

    async def async_select_option(self, option: str) -> None:
        target = 0 if option == _OFF else int(option)
        try:
            await self._heater.set_plateau_level(target)
        except (HcaloryNotConnected, HcaloryCommandError) as err:
            raise HomeAssistantError(str(err)) from err
