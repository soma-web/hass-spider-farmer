"""Base entity for Spider Farmer."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any

from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER
from .coordinator import SpiderFarmerConfigEntry, SpiderFarmerCoordinator
from .sfcloud import DeviceState
from .sfcloud.mqtt import config_at


def light_schedule(state: DeviceState) -> dict[str, Any] | None:
    """The light's time window (first `timePeriod` entry), if it has one.

    `startTime`/`endTime` are seconds after midnight, `brightness` in %, `fadeTime` (sunrise
    and sunset) in seconds.
    """
    periods = config_at(state.config, ["device", "light"]).get("timePeriod") or []
    return periods[0] if periods and isinstance(periods[0], dict) else None


def async_track_entities(
    entry: SpiderFarmerConfigEntry,
    add_entities: AddConfigEntryEntitiesCallback,
    factory: Callable[[], Iterable[SpiderFarmerEntity]],
) -> None:
    """Discover late capabilities once, preserving stable unique/entity IDs."""
    seen: set[str] = set()

    @callback
    def discover() -> None:
        new = []
        for entity in factory():
            if entity.unique_id not in seen:
                seen.add(entity.unique_id)
                new.append(entity)
        if new:
            add_entities(new)

    entry.async_on_unload(entry.runtime_data.async_add_listener(discover))
    discover()


class SpiderFarmerEntity(CoordinatorEntity[SpiderFarmerCoordinator]):
    """An entity belonging to one Spider Farmer device."""

    _attr_has_entity_name = True
    _live_component: str | None = None

    def __init__(self, coordinator: SpiderFarmerCoordinator, serial: str, key: str) -> None:
        super().__init__(coordinator)
        self._serial = serial
        self._attr_unique_id = f"{serial}_{key}"
        device = coordinator.devices[serial]
        sys = coordinator.mqtt.states[serial].sys or {}
        sys = sys.get("sys", sys)
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, serial)},
            name=device.name,
            manufacturer=MANUFACTURER,
            model=device.product_type,
            serial_number=serial,
            sw_version=sys.get("ver") or device.hardware_version,
            hw_version=sys.get("hwver"),
        )

    @property
    def device_state(self) -> DeviceState:
        return self.coordinator.mqtt.states[self._serial]

    @property
    def available(self) -> bool:
        return (
            super().available
            and self.coordinator.is_online(self._serial)
            and (
                self._live_component is None
                or self.coordinator.is_component_fresh(self._serial, self._live_component)
            )
        )

    def live(self, *path: str) -> dict[str, Any]:
        """Live status (getDevSta) at `path`, e.g. live("outlet", "O1")."""
        node: Any = self.device_state.dev or {}
        for key in path:
            node = node.get(key) if isinstance(node, dict) else None
        return node if isinstance(node, dict) else {}

    def config(self, *path: str) -> dict[str, Any]:
        """Stored configuration (getConfigFile) at `path`, e.g. config("device", "fan")."""
        return config_at(self.device_state.config, list(path))

    async def async_set_config(self, key_path: list[str], patch: dict[str, Any]) -> None:
        await self.coordinator.async_set_config(self._serial, key_path, patch)

    async def async_set_light_schedule(self, **changes: Any) -> None:
        """Change fields of the light's time window, keeping any further periods."""

        def build(current: dict[str, Any]) -> dict[str, Any]:
            raw = current.get("timePeriod")
            if not raw:
                raise HomeAssistantError(
                    translation_domain=DOMAIN, translation_key="daily_schedule_missing"
                )
            if not isinstance(raw, list) or not all(isinstance(p, dict) for p in raw):
                raise HomeAssistantError(
                    translation_domain=DOMAIN, translation_key="daily_schedule_complex"
                )
            periods = [dict(p) for p in raw]
            periods[0].update(changes)
            return {"timePeriod": periods}

        await self.coordinator.async_set_config(self._serial, ["device", "light"], build)
