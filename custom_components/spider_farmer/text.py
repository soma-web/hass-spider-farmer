"""Editable cloud outlet aliases, independently of outlet power control."""

from __future__ import annotations

from homeassistant.components.text import TextEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .coordinator import SpiderFarmerConfigEntry, SpiderFarmerCoordinator
from .entity import SpiderFarmerEntity, async_track_entities
from .sfcloud.outlet_names import outlet_device_type


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SpiderFarmerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    coordinator = entry.runtime_data
    async_track_entities(
        entry,
        async_add_entities,
        lambda: (
            SpiderFarmerOutletName(coordinator, serial, outlet)
            for serial, device in coordinator.devices.items()
            if outlet_device_type(device.product_type) is not None
            for outlet in ("O1", "O2", "O3", "O4", "O5")
            if outlet in ((coordinator.mqtt.states[serial].dev or {}).get("outlet") or {})
        ),
    )


class SpiderFarmerOutletName(SpiderFarmerEntity, TextEntity):
    _attr_entity_category = EntityCategory.CONFIG
    _attr_translation_key = "outlet_name"
    _attr_icon = "mdi:form-textbox"
    _attr_native_min = 1
    # A local UI limit; the backend maximum is not established by the captures.
    _attr_native_max = 255

    def __init__(self, coordinator: SpiderFarmerCoordinator, serial: str, outlet: str) -> None:
        super().__init__(coordinator, serial, f"outlet_name_{outlet.lower()}")
        self._outlet = outlet
        self._attr_translation_placeholders = {"number": outlet[1:]}

    @property
    def native_value(self) -> str | None:
        return self.coordinator.outlet_names.get(self._serial, {}).get(self._outlet)

    async def async_set_value(self, value: str) -> None:
        await self.coordinator.async_set_outlet_name(self._serial, self._outlet, value)
