"""Explicitly refresh cloud outlet aliases without polling the REST session."""

from __future__ import annotations

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import SpiderFarmerConfigEntry
from .entity import SpiderFarmerEntity
from .sfcloud.outlet_names import outlet_device_type


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SpiderFarmerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities(
        SpiderFarmerRefreshNames(entry.runtime_data, serial, "refresh_outlet_names")
        for serial, device in entry.runtime_data.devices.items()
        if outlet_device_type(device.product_type) is not None
    )


class SpiderFarmerRefreshNames(SpiderFarmerEntity, ButtonEntity):
    _attr_entity_category = EntityCategory.CONFIG
    _attr_translation_key = "refresh_outlet_names"
    _attr_icon = "mdi:refresh"

    async def async_press(self) -> None:
        await self.coordinator.async_refresh_outlet_names(self._serial)
