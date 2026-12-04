"""Hcalory HBU diesel heater over Bluetooth LE."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_ADDRESS, Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator

from .const import DOMAIN
from .heater import HcaloryHeater
from .protocol import HeaterStatus

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.BINARY_SENSOR, Platform.BUTTON, Platform.SELECT, Platform.SENSOR]


@dataclass
class HcaloryData:
    heater: HcaloryHeater
    coordinator: DataUpdateCoordinator[HeaterStatus | None]


type HcaloryConfigEntry = ConfigEntry[HcaloryData]


async def async_setup_entry(hass: HomeAssistant, entry: HcaloryConfigEntry) -> bool:
    address: str = entry.data[CONF_ADDRESS]

    coordinator: DataUpdateCoordinator[HeaterStatus | None] = DataUpdateCoordinator(
        hass,
        _LOGGER,
        config_entry=entry,
        name=f"{DOMAIN}_{address}",
        update_interval=None,  # push-only: data arrives from notifications
    )
    coordinator.data = None

    @callback
    def _on_status(status: HeaterStatus | None) -> None:
        coordinator.async_set_updated_data(status)

    heater = HcaloryHeater(hass, address, entry.title, _on_status)
    entry.runtime_data = HcaloryData(heater, coordinator)

    entry.async_create_background_task(
        hass, heater.run(), f"{DOMAIN}_{address}_connection"
    )
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: HcaloryConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.heater.stop()
    return unloaded
