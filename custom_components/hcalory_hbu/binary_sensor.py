"""Binary sensors."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import HcaloryConfigEntry
from .entity import HcaloryEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HcaloryConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities([HcaloryProblem(entry), HcaloryConnected(entry)])


class HcaloryProblem(HcaloryEntity, BinarySensorEntity):
    _attr_name = "Problem"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, entry: HcaloryConfigEntry) -> None:
        super().__init__(entry, "problem")

    @property
    def is_on(self) -> bool | None:
        status = self.coordinator.data
        return None if status is None else status.fault_code != 0


class HcaloryConnected(HcaloryEntity, BinarySensorEntity):
    """Always available, so a lost link shows as 'off' rather than unavailable."""

    _attr_name = "Connected"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(self, entry: HcaloryConfigEntry) -> None:
        super().__init__(entry, "connected")

    @property
    def available(self) -> bool:
        return True

    @property
    def is_on(self) -> bool:
        return self.coordinator.data is not None
