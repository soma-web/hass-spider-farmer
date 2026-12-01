"""Cloud aliases: identity preservation, confirmed writes and MQTT independence."""

from copy import deepcopy
from unittest.mock import patch

import pytest
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.spider_farmer.const import CONF_OUTLET_NAMES
from custom_components.spider_farmer.diagnostics import async_get_config_entry_diagnostics
from custom_components.spider_farmer.sfcloud import AuthError

from .conftest import SERIAL, FakeBroker
from .test_entities import _setup

API = "custom_components.spider_farmer.coordinator.SpiderFarmerApi"


class AliasCloud:
    def __init__(self) -> None:
        self.names = {"chap1": "Bench light", "chap2": "Extractor", "chap6": None}
        self.writes = []
        self.error = None
        self.confirm = True

    async def get_socket_names(self, serial, device_type):
        assert serial == SERIAL and device_type == 5
        if self.error:
            raise self.error
        return deepcopy(self.names)

    async def set_socket_name(self, serial, device_type, outlet, name):
        assert serial == SERIAL and device_type == 5
        self.writes.append((outlet, name))
        if self.confirm:
            self.names[f"chap{outlet}"] = name


async def refresh(hass: HomeAssistant) -> None:
    await hass.services.async_call(
        "button", "press", {"entity_id": "button.tent_refresh_outlet_names"}, blocking=True
    )
    await hass.async_block_till_done()


async def test_refresh_edit_and_restore_preserve_switch_identity_and_power(
    hass: HomeAssistant, config_entry: MockConfigEntry, broker: list[FakeBroker]
) -> None:
    await _setup(hass, config_entry)
    registry = er.async_get(hass)
    original_id = registry.async_get("switch.tent_outlet_1").unique_id
    cloud = AliasCloud()
    with patch(API, return_value=cloud):
        await refresh(hass)
        previous_snapshot = config_entry.data[CONF_OUTLET_NAMES]
        assert hass.states.get("text.tent_outlet_1_name").state == "Bench light"
        assert registry.async_get("switch.tent_outlet_1").original_name == "Bench light"
        for value in ("Bench light TEST", "Bench light"):
            await hass.services.async_call(
                "text",
                "set_value",
                {"entity_id": "text.tent_outlet_1_name", "value": value},
                blocking=True,
            )
            await hass.async_block_till_done()
            assert hass.states.get("text.tent_outlet_1_name").state == value
            assert registry.async_get("switch.tent_outlet_1").original_name == value
            assert value in hass.states.get("switch.tent_outlet_1").attributes["friendly_name"]
    assert previous_snapshot[SERIAL]["O1"] == "Bench light"
    assert config_entry.data[CONF_OUTLET_NAMES][SERIAL]["O2"] == "Extractor"
    assert registry.async_get("switch.tent_outlet_1").unique_id == original_id
    assert hass.states.get("switch.tent_outlet_1").state == "on"
    assert broker[0].commands == []
    assert cloud.writes == [(1, "Bench light TEST"), (1, "Bench light")]


async def test_local_entity_name_override_is_preserved(
    hass: HomeAssistant, config_entry: MockConfigEntry, broker: list[FakeBroker]
) -> None:
    await _setup(hass, config_entry)
    registry = er.async_get(hass)
    registry.async_update_entity("switch.tent_outlet_1", name="My local name")
    with patch(API, return_value=AliasCloud()):
        await refresh(hass)
    assert registry.async_get("switch.tent_outlet_1").name == "My local name"
    assert registry.async_get("switch.tent_outlet_1").original_name == "Bench light"
    assert "My local name" in hass.states.get("switch.tent_outlet_1").attributes["friendly_name"]


async def test_rejected_rest_session_keeps_cached_names_and_mqtt_controls(
    hass: HomeAssistant, config_entry: MockConfigEntry, broker: list[FakeBroker]
) -> None:
    await _setup(hass, config_entry)
    cloud = AliasCloud()
    with patch(API, return_value=cloud):
        await refresh(hass)
        cloud.error = AuthError("102", "replaced", "udm/getSocketCustomizeName/v2")
        with patch.object(type(config_entry), "async_start_reauth") as reauth:
            with pytest.raises(HomeAssistantError):
                await refresh(hass)
            reauth.assert_called_once()
    assert hass.states.get("text.tent_outlet_1_name").state == "Bench light"
    assert hass.states.get("binary_sensor.tent_connectivity").state == "on"
    await hass.services.async_call(
        "switch", "turn_on", {"entity_id": "switch.tent_outlet_3"}, blocking=True
    )
    assert broker[0].commands[-1]["O3"]["mOnOff"] == 1


async def test_unconfirmed_cloud_write_does_not_publish_requested_name(
    hass: HomeAssistant, config_entry: MockConfigEntry, broker: list[FakeBroker]
) -> None:
    await _setup(hass, config_entry)
    cloud = AliasCloud()
    cloud.confirm = False
    with patch(API, return_value=cloud):
        await refresh(hass)
        with pytest.raises(HomeAssistantError):
            await hass.services.async_call(
                "text",
                "set_value",
                {"entity_id": "text.tent_outlet_1_name", "value": "Unconfirmed"},
                blocking=True,
            )
    assert hass.states.get("text.tent_outlet_1_name").state == "Bench light"
    assert config_entry.data[CONF_OUTLET_NAMES][SERIAL]["O1"] == "Bench light"
    assert broker[0].commands == []


async def test_restart_uses_cached_names_without_rest_and_redacts_diagnostics(
    hass: HomeAssistant, config_entry: MockConfigEntry, broker: list[FakeBroker]
) -> None:
    await _setup(hass, config_entry)
    with patch(API, return_value=AliasCloud()):
        await refresh(hass)
    assert await hass.config_entries.async_unload(config_entry.entry_id)
    with patch(API) as api:
        assert await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()
        api.assert_not_called()
    assert hass.states.get("text.tent_outlet_1_name").state == "Bench light"
    diagnostics = await async_get_config_entry_diagnostics(hass, config_entry)
    assert "Bench light" not in str(diagnostics)
    assert "Extractor" not in str(diagnostics)


async def test_unsupported_model_does_not_offer_unverified_alias_controls(
    hass: HomeAssistant, config_entry: MockConfigEntry, broker: list[FakeBroker]
) -> None:
    devices = deepcopy(config_entry.data["devices"])
    devices[0]["productType"] = "SF-GGS-CB"
    other_entry = MockConfigEntry(
        domain=config_entry.domain,
        title=config_entry.title,
        unique_id=config_entry.unique_id,
        data={**config_entry.data, "devices": devices},
    )
    await _setup(hass, other_entry)
    assert not hass.states.async_entity_ids("text")
    assert not hass.states.async_entity_ids("button")
