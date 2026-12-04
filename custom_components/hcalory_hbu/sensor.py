"""Sensors."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import EntityCategory, UnitOfElectricPotential, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import HcaloryConfigEntry
from .const import FAULTS
from .entity import HcaloryEntity
from .protocol import HeaterStatus


@dataclass(frozen=True, kw_only=True)
class HcalorySensorDescription(SensorEntityDescription):
    value: Callable[[HeaterStatus], float | int | str | None]


SENSORS: tuple[HcalorySensorDescription, ...] = (
    HcalorySensorDescription(
        key="voltage",
        name="Supply voltage",
        device_class=SensorDeviceClass.VOLTAGE,
        native_unit_of_measurement=UnitOfElectricPotential.VOLT,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value=lambda s: s.voltage,
    ),
    HcalorySensorDescription(
        key="body_temperature",
        name="Heater body temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value=lambda s: s.body_temp_c,
    ),
    HcalorySensorDescription(
        key="ambient_temperature",
        name="Ambient temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=1,
        value=lambda s: s.ambient_temp_c,
    ),
    HcalorySensorDescription(
        key="fault",
        name="Fault",
        icon="mdi:alert-circle-outline",
        value=lambda s: (
            "OK" if s.fault is None
            else f"{s.fault} {FAULTS.get(s.fault_code, '')}".strip()
        ),
    ),
    HcalorySensorDescription(
        key="plateau_level",
        name="High plateau level",
        icon="mdi:image-filter-hdr",
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda s: s.plateau_level,
    ),
    HcalorySensorDescription(
        key="raw_status",
        name="Raw status frame",
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value=lambda s: s.raw.hex(" "),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: HcaloryConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    async_add_entities(
        [HcalorySensor(entry, d) for d in SENSORS] + [HcaloryFirmwareSensor(entry)]
    )


class HcalorySensor(HcaloryEntity, SensorEntity):
    entity_description: HcalorySensorDescription

    def __init__(self, entry: HcaloryConfigEntry, description: HcalorySensorDescription) -> None:
        super().__init__(entry, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> float | int | str | None:
        status = self.coordinator.data
        return None if status is None else self.entity_description.value(status)


class HcaloryFirmwareSensor(HcaloryEntity, SensorEntity):
    _attr_name = "Firmware"
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _attr_icon = "mdi:chip"

    def __init__(self, entry: HcaloryConfigEntry) -> None:
        super().__init__(entry, "firmware")

    @property
    def available(self) -> bool:
        return self._heater.firmware is not None

    @property
    def native_value(self) -> str | None:
        return self._heater.firmware
