"""Reproduce partial startup reports, late sensors and stale cached components."""

from copy import deepcopy
from time import monotonic
from unittest.mock import patch

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.spider_farmer.const import DOMAIN, OFFLINE_AFTER_SECONDS

from .conftest import DEV_STA, SERIAL, SYS_STA, FakeBroker
from .test_entities import _setup


async def test_late_sensors_reappear_once_and_survive_partial_reports_and_reload(
    hass: HomeAssistant, config_entry: MockConfigEntry, broker: list[FakeBroker]
) -> None:
    light_only = {"light": {"level": 0}}
    with patch("tests_ha.conftest.DEV_STA", light_only):
        await _setup(hass, config_entry)
        assert hass.states.get("sensor.tent_temperature") is None
        broker[0].reply("getDevSta", deepcopy(DEV_STA))
        await hass.async_block_till_done()
        assert hass.states.get("sensor.tent_temperature").state == "21.1"
        assert hass.states.get("sensor.tent_humidity").state == "59.8"
        registry = er.async_get(hass)
        original = registry.async_get("sensor.tent_temperature")
        registry.async_update_entity(original.entity_id, name="My air temperature")
        for _ in range(3):
            broker[0].reply("getDevSta", light_only)
        await hass.async_block_till_done()
        assert hass.states.get(original.entity_id).state == "21.1"
        assert hass.states.get("fan.tent_circulation_fan").state == "on"
        matches = [e for e in registry.entities.values() if e.unique_id == f"{SERIAL}_temperature"]
        assert len(matches) == 1

        previous_coordinator = config_entry.runtime_data
        assert await hass.config_entries.async_unload(config_entry.entry_id)
        assert not previous_coordinator._listeners
        assert await hass.config_entries.async_setup(config_entry.entry_id)
        await hass.async_block_till_done()
        broker[-1].reply("getDevSta", deepcopy(DEV_STA))
        await hass.async_block_till_done()
        current = registry.async_get_entity_id("sensor", DOMAIN, original.unique_id)
        assert current == original.entity_id
        assert hass.states.get(current).state == "21.1"
        assert hass.states.get(current).attributes["friendly_name"] == "My air temperature"
        assert registry.async_get(current).name == "My air temperature"
    assert all(not b.commands for b in broker)


async def test_late_actuators_and_controls_are_discovered_without_restart(
    hass: HomeAssistant, config_entry: MockConfigEntry, broker: list[FakeBroker]
) -> None:
    with patch("tests_ha.conftest.DEV_STA", {"sensor": {"temp": 20}}):
        await _setup(hass, config_entry, enable_advanced_light=True)
    assert hass.states.get("light.tent_light") is None
    assert hass.states.get("fan.tent_circulation_fan") is None
    broker[0].reply("getDevSta", deepcopy(DEV_STA))
    await hass.async_block_till_done()
    for entity_id in (
        "light.tent_light",
        "fan.tent_circulation_fan",
        "fan.tent_exhaust_fan",
        "select.tent_light_mode",
        "number.tent_light_target_brightness",
        "number.tent_oscillation",
        "time.tent_light_on",
        "switch.tent_outlet_1",
        "text.tent_outlet_1_name",
        "sensor.tent_light_duration",
    ):
        assert hass.states.get(entity_id) is not None, entity_id
    assert er.async_get(hass).async_get_entity_id("sensor", DOMAIN, f"{SERIAL}_co2") is None
    assert broker[0].commands == []


async def test_unrelated_pushes_do_not_keep_old_sensor_or_fan_values_available(
    hass: HomeAssistant, config_entry: MockConfigEntry, broker: list[FakeBroker]
) -> None:
    await _setup(hass, config_entry)
    state = config_entry.runtime_data.mqtt.states[SERIAL]
    old = monotonic() - OFFLINE_AFTER_SECONDS - 1
    state.dev_updated["sensor"] = old
    state.dev_updated["fan"] = old
    broker[0].reply("getDevSta", {"light": {"level": 50}})
    broker[0].reply("getSysSta", SYS_STA)
    await hass.async_block_till_done()
    assert hass.states.get("sensor.tent_temperature").state == "unavailable"
    assert hass.states.get("fan.tent_circulation_fan").state == "unavailable"
    assert hass.states.get("binary_sensor.tent_connectivity").state == "on"
    assert hass.states.get("light.tent_light").state == "on"
    broker[0].reply("getDevSta", {"sensor": {"temp": 22}, "fan": {"level": 0}})
    await hass.async_block_till_done()
    assert hass.states.get("sensor.tent_temperature").state == "22"
    assert hass.states.get("sensor.tent_humidity").state == "unknown"
    assert hass.states.get("fan.tent_circulation_fan").state == "off"
    assert broker[0].commands == []


async def test_late_soil_probes_are_discovered_and_empty_list_clears_their_values(
    hass: HomeAssistant, config_entry: MockConfigEntry, broker: list[FakeBroker]
) -> None:
    await _setup(hass, config_entry)
    broker[0].reply(
        "getDevSta",
        {
            "sensors": [
                {"id": "AA01", "tempSoil": 20},
                {"id": "AA02", "tempSoil": 21},
            ]
        },
    )
    await hass.async_block_till_done()
    registry = er.async_get(hass)
    probe = registry.async_get_entity_id("sensor", DOMAIN, f"{SERIAL}_probe_aa02_soil_temperature")
    assert hass.states.get(probe).state == "21"
    broker[0].reply("getDevSta", {"sensors": []})
    await hass.async_block_till_done()
    assert hass.states.get(probe).state == "unknown"
    assert broker[0].commands == []
