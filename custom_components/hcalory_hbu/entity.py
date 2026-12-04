"""Base entity."""

from __future__ import annotations

from homeassistant.helpers.device_registry import CONNECTION_BLUETOOTH, DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import HcaloryConfigEntry
from .const import DOMAIN


class HcaloryEntity(CoordinatorEntity):
    _attr_has_entity_name = True

    def __init__(self, entry: HcaloryConfigEntry, key: str) -> None:
        super().__init__(entry.runtime_data.coordinator)
        self._heater = entry.runtime_data.heater
        address = self._heater.address
        self._attr_unique_id = f"{address}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, address)},
            connections={(CONNECTION_BLUETOOTH, address)},
            name=entry.title,
            manufacturer="Hcalory",
            model="HBU-3",
        )

    @property
    def available(self) -> bool:
        return self.coordinator.data is not None
