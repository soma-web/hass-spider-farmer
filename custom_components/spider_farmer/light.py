"""Grow light with brightness (level 0–100 %)."""

from __future__ import annotations

from datetime import time
from typing import Any

from homeassistant.components.light import ATTR_BRIGHTNESS, ColorMode, LightEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util.color import brightness_to_value, value_to_brightness

from .const import MODE_MANUAL
from .coordinator import SpiderFarmerConfigEntry, SpiderFarmerCoordinator
from .entity import SpiderFarmerEntity, async_track_entities, light_schedule

LEVEL_RANGE = (1, 100)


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
            SpiderFarmerLight(coordinator, serial)
            for serial, state in coordinator.mqtt.states.items()
            if "light" in (state.dev or {})
        ),
    )


class SpiderFarmerLight(SpiderFarmerEntity, LightEntity):
    """Light on the controller's light port.

    Switching or dimming puts the light into manual mode (`modeType` 0), like changing it
    in the app does; otherwise the schedule or PPFD mode would ignore the command.
    The light mode select switches back to the schedule.
    """

    _attr_translation_key = "light"
    _live_component = "light"
    _attr_color_mode = ColorMode.BRIGHTNESS
    _attr_supported_color_modes = {ColorMode.BRIGHTNESS}

    def __init__(self, coordinator: SpiderFarmerCoordinator, serial: str) -> None:
        super().__init__(coordinator, serial, "light")

    @property
    def _level(self) -> int | None:
        return self.live("light").get("level")

    @property
    def is_on(self) -> bool | None:
        level = self._level
        return None if level is None else level > 0

    @property
    def brightness(self) -> int | None:
        level = self._level
        return value_to_brightness(LEVEL_RANGE, level) if level else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        period = light_schedule(self.device_state)
        return {
            "mode_type": self.config("device", "light").get("modeType"),
            "daily_light_window": {
                "start_seconds": period.get("startTime"),
                "end_seconds": period.get("endTime"),
                "brightness": period.get("brightness"),
            }
            if period
            else None,
        }

    async def async_turn_on(self, **kwargs: Any) -> None:
        patch: dict[str, Any] = {"modeType": MODE_MANUAL, "mOnOff": 1}
        if ATTR_BRIGHTNESS in kwargs:
            patch["mLevel"] = max(
                1, round(brightness_to_value(LEVEL_RANGE, kwargs[ATTR_BRIGHTNESS]))
            )
        elif not self.config("device", "light").get("mLevel"):
            patch["mLevel"] = LEVEL_RANGE[1]
        await self.async_set_config(["device", "light"], patch)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.async_set_config(["device", "light"], {"modeType": MODE_MANUAL, "mOnOff": 0})

    async def async_set_daily_light_schedule(
        self, start_time: time, end_time: time, brightness: int
    ) -> None:
        """Set and activate one daily window, including on an unconfigured light."""
        await self.coordinator.async_set_daily_light_schedule(
            self._serial, start_time, end_time, brightness
        )
