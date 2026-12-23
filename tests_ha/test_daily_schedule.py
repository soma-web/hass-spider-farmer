"""Exercise the complete daily-light action through HA, without real devices."""

from copy import deepcopy
from unittest.mock import patch

import pytest
import voluptuous as vol
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.service import _load_services_file
from homeassistant.loader import async_get_integration
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.spider_farmer.const import DOMAIN

from .conftest import FakeBroker
from .test_entities import _setup

TARGET = "light.tent_light"


async def set_window(hass: HomeAssistant, **overrides) -> None:
    await hass.services.async_call(
        DOMAIN,
        "set_daily_light_schedule",
        {
            "entity_id": TARGET,
            "start_time": "08:00:00",
            "end_time": "20:00:00",
            "brightness": 60,
            **overrides,
        },
        blocking=True,
    )
    await hass.async_block_till_done()


async def test_daily_window_remains_readable_and_editable_with_advanced_entities_disabled(
    hass: HomeAssistant, config_entry: MockConfigEntry, broker: list[FakeBroker]
) -> None:
    await _setup(hass, config_entry)
    registry = er.async_get(hass)
    advanced = (
        "time.tent_light_on",
        "time.tent_light_off",
        "number.tent_light_target_brightness",
        "number.tent_light_sunrise_sunset",
    )
    assert all(
        registry.async_get(entity_id).disabled_by is er.RegistryEntryDisabler.INTEGRATION
        for entity_id in advanced
    )
    assert all(hass.states.get(entity_id) is None for entity_id in advanced)
    assert hass.states.get(TARGET).attributes["daily_light_window"] == {
        "start_seconds": 64800,
        "end_seconds": 21600,
        "brightness": 80,
    }
    assert broker[0].commands == []
    await set_window(hass)
    assert hass.states.get(TARGET).attributes["daily_light_window"] == {
        "start_seconds": 28800,
        "end_seconds": 72000,
        "brightness": 60,
    }
    assert all(
        registry.async_get(entity_id).disabled_by is er.RegistryEntryDisabler.INTEGRATION
        for entity_id in advanced
    )
    assert registry.async_get("number.tent_oscillation").disabled_by is None
    assert registry.async_get("text.tent_outlet_1_name").disabled_by is None
    assert len(broker[0].commands) == 1


async def test_create_daily_window_and_update_existing_entities(
    hass: HomeAssistant, config_entry: MockConfigEntry, broker: list[FakeBroker]
) -> None:
    await _setup(hass, config_entry, enable_advanced_light=True)
    # Validate just our metadata; enumerating every core service would also
    # require unrelated integrations' optional dependencies (e.g. voice).
    integration = await async_get_integration(hass, DOMAIN)
    descriptions = await hass.async_add_executor_job(_load_services_file, integration)
    description = descriptions["set_daily_light_schedule"]
    assert description["name"] == "Set daily light window"
    assert set(description["fields"]) == {"start_time", "end_time", "brightness"}
    assert all(field["required"] for field in description["fields"].values())
    assert description["target"]["entity"][0]["integration"] == DOMAIN
    # Match the real lab's manual-only light configuration on the fresh read.
    broker[0].config["configFile"]["device"]["light"] = {
        "modeType": 0,
        "mOnOff": 0,
        "mLevel": 100,
        "darkTemp": 30,
    }
    await set_window(hass)
    command = broker[0].commands[-1]
    assert command["keyPath"] == ["device", "light"]
    assert command["light"] == {
        "modeType": 1,
        "lastAutoModeType": 1,
        "mOnOff": 0,
        "mLevel": 100,
        "darkTemp": 30,
        "timePeriod": [
            {
                "enabled": 1,
                "weekmask": 127,
                "startTime": 28800,
                "endTime": 72000,
                "brightness": 60,
                "fadeTime": 0,
            }
        ],
    }
    assert len(broker[0].commands) == 1
    assert hass.states.get("select.tent_light_mode").state == "schedule"
    assert hass.states.get("time.tent_light_on").state == "08:00:00"
    assert hass.states.get("time.tent_light_off").state == "20:00:00"
    assert hass.states.get("number.tent_light_target_brightness").state == "60"
    assert hass.states.get("sensor.tent_light_duration").state == "12.0"


async def test_overnight_window_preserves_fresh_app_settings(
    hass: HomeAssistant, config_entry: MockConfigEntry, broker: list[FakeBroker]
) -> None:
    await _setup(hass, config_entry)
    light = broker[0].config["configFile"]["device"]["light"]
    light["offTemp"] = 42  # New app setting, absent in the original cache.
    light["timePeriod"][0]["fadeTime"] = 300
    await set_window(hass, start_time="18:00:00", end_time="06:00:00")
    sent = broker[0].commands[-1]["light"]
    assert sent["offTemp"] == 42
    assert sent["timePeriod"][0]["fadeTime"] == 300
    assert sent["timePeriod"][0]["startTime"] == 64800
    assert sent["timePeriod"][0]["endTime"] == 21600
    assert hass.states.get("sensor.tent_light_duration").state == "12.0"


@pytest.mark.parametrize("kind", ["multiple", "invalid", "planting"])
async def test_complex_plans_are_not_overwritten(
    hass: HomeAssistant, config_entry: MockConfigEntry, broker: list[FakeBroker], kind
) -> None:
    await _setup(hass, config_entry)
    config = broker[0].config["configFile"]
    light = config["device"]["light"]
    if kind == "multiple":
        light["timePeriod"].append(deepcopy(light["timePeriod"][0]))
    elif kind == "invalid":
        light["timePeriod"] = [None]
    else:
        config["plan"] = {"enabled": 1, "stage": [{"stageId": 1}]}
    original = deepcopy(config)
    with pytest.raises(HomeAssistantError):
        await set_window(hass)
    assert broker[0].commands == []
    assert broker[0].config["configFile"] == original


@pytest.mark.parametrize(
    "overrides",
    [{"end_time": "08:00:00"}, {"brightness": 0}, {"brightness": 101}, {"start_time": "invalid"}],
)
async def test_invalid_input_never_sends_a_command(
    hass: HomeAssistant, config_entry: MockConfigEntry, broker: list[FakeBroker], overrides
) -> None:
    await _setup(hass, config_entry)
    with pytest.raises((HomeAssistantError, vol.Invalid)):
        await set_window(hass, **overrides)
    assert broker[0].commands == []


async def test_failed_config_read_does_not_use_stale_cache(
    hass: HomeAssistant, config_entry: MockConfigEntry, broker: list[FakeBroker]
) -> None:
    await _setup(hass, config_entry)
    with patch.object(config_entry.runtime_data.mqtt, "query", return_value={"code": 500}):
        with pytest.raises(HomeAssistantError):
            await set_window(hass)
    assert broker[0].commands == []


async def test_missing_periods_have_visible_controls_and_clear_initialization_error(
    hass: HomeAssistant, config_entry: MockConfigEntry, broker: list[FakeBroker]
) -> None:
    from .conftest import CONFIG_FILE

    manual = deepcopy(CONFIG_FILE)
    manual["configFile"]["device"]["light"] = {"modeType": 0, "mOnOff": 0, "mLevel": 100}
    with patch("tests_ha.conftest.CONFIG_FILE", manual):
        await _setup(hass, config_entry, enable_advanced_light=True)
    assert hass.states.get("time.tent_light_on").state == "unknown"
    assert hass.states.get("number.tent_light_target_brightness").state == "unknown"
    with pytest.raises(HomeAssistantError):
        await hass.services.async_call(
            "time",
            "set_value",
            {"entity_id": "time.tent_light_on", "time": "08:00:00"},
            blocking=True,
        )
    assert broker[0].commands == []
    await set_window(hass)
    assert hass.states.get("time.tent_light_on").state == "08:00:00"
