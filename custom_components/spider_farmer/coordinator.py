"""Coordinator: keeps the cloud MQTT connection and fans out device state."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable
from datetime import time as clock_time
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.exceptions import ConfigEntryNotReady, HomeAssistantError
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    COMMAND_TIMEOUT_SECONDS,
    CONF_DEVICES,
    CONF_MQTT_PASSWORD,
    CONF_MQTT_USERNAME,
    CONF_OUTLET_NAMES,
    CONF_TOKEN,
    CONF_USER_ID,
    CONFIG_REFRESH_SECONDS,
    DOMAIN,
    FIRST_DATA_TIMEOUT_SECONDS,
    OFFLINE_AFTER_SECONDS,
    POLL_INTERVAL_SECONDS,
)
from .sfcloud import (
    AuthError,
    CannotConnect,
    Device,
    DeviceState,
    SpiderFarmerApi,
    SpiderFarmerError,
    SpiderFarmerMqtt,
)
from .sfcloud.mqtt import GET_CONFIG_FILE, GET_DEV_STA, GET_SYS_STA, config_at
from .sfcloud.outlet_names import outlet_device_type, parse_outlet_names

_LOGGER = logging.getLogger(__name__)

type SpiderFarmerConfigEntry = ConfigEntry[SpiderFarmerCoordinator]

_STATE_METHODS = (GET_DEV_STA, GET_SYS_STA, GET_CONFIG_FILE)


def devices_from_entry(entry: ConfigEntry) -> list[Device]:
    """Devices stored in the config entry (REST is only needed at setup, see D11)."""
    return [Device.from_api(raw) for raw in entry.data[CONF_DEVICES]]


class SpiderFarmerCoordinator(DataUpdateCoordinator[dict[str, DeviceState]]):
    """Push-driven: MQTT messages update the data; polling is only a fallback.

    Every push calls `async_set_updated_data`, which also reschedules the poll,
    so `_async_update_data` only runs when the device stops pushing.
    """

    config_entry: SpiderFarmerConfigEntry

    def __init__(self, hass: HomeAssistant, entry: SpiderFarmerConfigEntry) -> None:
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(seconds=POLL_INTERVAL_SECONDS),
        )
        self.devices = {d.serial: d for d in devices_from_entry(entry)}
        self.outlet_names = {
            serial: dict(names)
            for serial, names in entry.data.get(CONF_OUTLET_NAMES, {}).items()
            if isinstance(names, dict)
        }
        self._names_lock = asyncio.Lock()
        self._command_locks = {serial: asyncio.Lock() for serial in self.devices}
        self.mqtt = SpiderFarmerMqtt(
            entry.data[CONF_MQTT_USERNAME],
            entry.data[CONF_MQTT_PASSWORD],
            entry.data[CONF_USER_ID],
            self.devices.values(),
            on_message=self._on_message,
            on_connection_change=self._on_connection_change,
        )
        self._last_seen: dict[str, float] = {}
        self._config_requested: dict[str, float] = {s: time.monotonic() for s in self.devices}
        self._first_data = asyncio.Event()

    async def async_start(self) -> None:
        """Connect and wait until every device reported its status once."""
        self.config_entry.async_create_background_task(
            self.hass, self._async_run(), f"{DOMAIN}_mqtt_{self.config_entry.entry_id}"
        )
        try:
            async with asyncio.timeout(FIRST_DATA_TIMEOUT_SECONDS):
                await self._first_data.wait()
        except TimeoutError as err:
            raise ConfigEntryNotReady("No status received from the Spider Farmer cloud") from err

    async def _async_run(self) -> None:
        try:
            await self.mqtt.run()
        except AuthError:
            _LOGGER.warning("Spider Farmer MQTT login rejected, re-authentication required")
            self.config_entry.async_start_reauth(self.hass)

    @callback
    def _on_connection_change(self, connected: bool) -> None:
        _LOGGER.debug("MQTT connected: %s", connected)
        if not connected and self.data is not None:
            self.async_update_listeners()

    @callback
    def _on_message(self, serial: str | None, msg: dict[str, Any]) -> None:
        if serial not in self.devices or msg.get("method") not in _STATE_METHODS:
            if serial is None:
                _LOGGER.debug("Account message: %s", msg)
            return
        if msg.get("code", 200) not in (200, "200") or not isinstance(msg.get("data"), dict):
            return
        now = time.monotonic()
        self._last_seen[serial] = now
        if now - self._config_requested.get(serial, now) > CONFIG_REFRESH_SECONDS:
            self._config_requested[serial] = now
            self.config_entry.async_create_background_task(
                self.hass, self.mqtt.request(serial, GET_CONFIG_FILE), f"{DOMAIN}_config_refresh"
            )
        if all(self.mqtt.states[s].dev is not None for s in self.devices):
            self._first_data.set()
        if self._first_data.is_set():
            self.async_set_updated_data(self.mqtt.states)

    async def _async_update_data(self) -> dict[str, DeviceState]:
        if not self.mqtt.connected:
            raise UpdateFailed("Not connected to the Spider Farmer cloud")
        for serial in self.devices:
            for method in _STATE_METHODS:
                await self.mqtt.request(serial, method)
        return self.mqtt.states

    async def async_set_config(
        self,
        serial: str,
        key_path: list[str],
        patch: dict[str, Any] | Callable[[dict[str, Any]], dict[str, Any]],
    ) -> None:
        """Send a config change; the device confirms by pushing its new state.

        The full sub-config is sent, so it is re-read first – otherwise changes
        made in the app since our last read would be overwritten.
        """
        async with self._command_locks[serial]:
            try:
                reply = await self.mqtt.query(
                    serial, GET_CONFIG_FILE, timeout=COMMAND_TIMEOUT_SECONDS
                )
                if callable(patch):
                    # The basic schedule must be built from THIS successful read,
                    # not a cached plan that may have changed in the app.
                    data = reply.get("data")
                    if reply.get("code") != 200 or not isinstance(data, dict):
                        raise CannotConnect("Configuration read was not confirmed")
                    current = config_at(data, key_path)
                    if not current:
                        raise CannotConnect("Light configuration is missing")
                    changes = patch(current)
                else:
                    changes = patch
                await self.mqtt.set_config(serial, key_path, changes)
            except (CannotConnect, TimeoutError) as err:
                raise HomeAssistantError(
                    translation_domain=DOMAIN, translation_key="command_failed"
                ) from err
        # Reflect the change right away; the device's push follows within seconds.
        self.async_update_listeners()

    async def async_set_daily_light_schedule(
        self, serial: str, start: clock_time, end: clock_time, brightness: int
    ) -> None:
        """Basic PS5 mode: one daily period, with no silent complex-plan replacement."""
        if self.devices[serial].product_type != "SF-GGS-PS5":
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="daily_schedule_unsupported"
            )
        start_seconds = start.hour * 3600 + start.minute * 60 + start.second
        end_seconds = end.hour * 3600 + end.minute * 60 + end.second
        if (
            start.tzinfo is not None
            or end.tzinfo is not None
            or start_seconds == end_seconds
            or not 1 <= brightness <= 100
        ):
            raise HomeAssistantError(
                translation_domain=DOMAIN, translation_key="daily_schedule_invalid"
            )

        def build(current: dict[str, Any]) -> dict[str, Any]:
            periods = current.get("timePeriod", [])
            if (
                not isinstance(periods, list)
                or len(periods) > 1
                or (periods and not isinstance(periods[0], dict))
            ):
                raise HomeAssistantError(
                    translation_domain=DOMAIN, translation_key="daily_schedule_complex"
                )
            # Do not silently override an active planting/stage plan.
            plan = config_at(self.mqtt.states[serial].config, ["plan"])
            if plan.get("enabled"):
                raise HomeAssistantError(
                    translation_domain=DOMAIN, translation_key="daily_schedule_complex"
                )
            period = {"fadeTime": 0, **(periods[0] if periods else {})}
            period.update(
                enabled=1,
                weekmask=127,
                startTime=start_seconds,
                endTime=end_seconds,
                brightness=brightness,
            )
            return {"timePeriod": [period], "modeType": 1, "lastAutoModeType": 1}

        await self.async_set_config(serial, ["device", "light"], build)

    def is_online(self, serial: str) -> bool:
        last = self._last_seen.get(serial)
        return (
            self.mqtt.connected
            and last is not None
            and time.monotonic() - last < OFFLINE_AFTER_SECONDS
        )

    def is_component_fresh(self, serial: str, component: str) -> bool:
        """Unrelated pushes must not keep an old measurement looking current."""
        updated = self.mqtt.states[serial].dev_updated.get(component)
        return updated is not None and time.monotonic() - updated < OFFLINE_AFTER_SECONDS

    def _names_api(self, serial: str) -> tuple[SpiderFarmerApi, int]:
        device_type = outlet_device_type(self.devices[serial].product_type)
        if device_type is None:
            raise HomeAssistantError("Cloud outlet names are not verified for this model")
        return SpiderFarmerApi(
            async_get_clientsession(self.hass), self.config_entry.data[CONF_TOKEN]
        ), device_type

    def _store_names(self, serial: str, names: dict[str, str]) -> None:
        self.outlet_names = {**self.outlet_names, serial: dict(names)}
        self.hass.config_entries.async_update_entry(
            self.config_entry,
            data={
                **self.config_entry.data,
                CONF_OUTLET_NAMES: {key: dict(value) for key, value in self.outlet_names.items()},
            },
        )
        self.async_update_listeners()

    def _names_error(self, err: SpiderFarmerError) -> HomeAssistantError:
        if isinstance(err, AuthError):
            # Only an explicit cloud-name operation asks for REST reauth.
            # Keep the independent, healthy MQTT connection running.
            self.config_entry.async_start_reauth(self.hass)
            key = "names_auth_required"
        else:
            key = "names_failed"
        return HomeAssistantError(translation_domain=DOMAIN, translation_key=key)

    async def async_refresh_outlet_names(self, serial: str) -> None:
        """Explicit refresh: normal operation and restart require MQTT only."""
        async with self._names_lock:
            api, device_type = self._names_api(serial)
            try:
                raw = await api.get_socket_names(serial, device_type)
            except SpiderFarmerError as err:
                raise self._names_error(err) from err
            if not isinstance(raw, dict):
                raise HomeAssistantError(translation_domain=DOMAIN, translation_key="names_failed")
            self._store_names(serial, parse_outlet_names(raw))

    async def async_set_outlet_name(self, serial: str, outlet: str, name: str) -> None:
        """Write one cloud alias and confirm it with a fresh read, never MQTT control."""
        if outlet not in {"O1", "O2", "O3", "O4", "O5"} or not name.strip():
            raise HomeAssistantError(translation_domain=DOMAIN, translation_key="name_invalid")
        async with self._names_lock:
            api, device_type = self._names_api(serial)
            try:
                await api.set_socket_name(serial, device_type, int(outlet[1:]), name)
                raw = await api.get_socket_names(serial, device_type)
            except SpiderFarmerError as err:
                raise self._names_error(err) from err
            if not isinstance(raw, dict):
                raise HomeAssistantError(
                    translation_domain=DOMAIN, translation_key="name_unconfirmed"
                )
            names = parse_outlet_names(raw)
            self._store_names(serial, names)
            if names.get(outlet) != name:
                raise HomeAssistantError(
                    translation_domain=DOMAIN, translation_key="name_unconfirmed"
                )
