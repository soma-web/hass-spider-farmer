"""Tests for MQTT message handling and command building (no broker needed)."""

from __future__ import annotations

import copy
import json
from typing import Any

from sfcloud import Device, SpiderFarmerMqtt
from sfcloud.mqtt import build_set_config, config_at

DEVICE = Device.from_api({"deviceSerialnum": "S1", "productType": "SF-GGS-PS5"})
BLOWER = {"modeType": 0, "minSpeed": 0, "maxSpeed": 36, "mOnOff": 0, "mLevel": 35}


class FakeClient:
    def __init__(self) -> None:
        self.published: list[tuple[str, dict[str, Any]]] = []

    async def publish(self, topic: str, payload: str) -> None:
        self.published.append((topic, json.loads(payload)))


def make() -> tuple[SpiderFarmerMqtt, FakeClient, list]:
    received: list = []
    mqtt = SpiderFarmerMqtt("u", "p", 42, [DEVICE], on_message=lambda s, m: received.append((s, m)))
    client = FakeClient()
    mqtt._client = client  # type: ignore[assignment]
    return mqtt, client, received


O3 = {"modeType": 0, "tempAdd": 1, "mOnOff": 0}
CONFIG = {"configFile": {"device": {"blower": BLOWER}, "outlet": {"O3": O3}}}


def test_config_at() -> None:
    assert config_at(CONFIG, ["device", "blower"]) == BLOWER
    assert config_at(CONFIG, ["outlet", "O3"]) == O3
    assert config_at(CONFIG, ["device", "missing"]) == {}
    assert config_at(None, ["device", "blower"]) == {}


def test_build_set_config_sends_full_object() -> None:
    cmd = build_set_config("S1", "42", ["device", "blower"], BLOWER, {"mOnOff": 1})
    assert cmd["method"] == "setConfigField"
    assert cmd["params"]["keyPath"] == ["device", "blower"]
    assert cmd["params"]["blower"] == {**BLOWER, "mOnOff": 1}


def test_handle_updates_state_and_calls_back() -> None:
    mqtt, _, received = make()
    msg = {"method": "getDevSta", "pid": "S1", "code": 200, "data": {"sensor": {"temp": 20.9}}}
    mqtt._handle(DEVICE.up_topic, json.dumps(msg).encode())
    assert mqtt.states["S1"].dev == {"sensor": {"temp": 20.9}}
    assert received == [("S1", msg)]


def test_handle_ignores_garbage() -> None:
    mqtt, _, received = make()
    mqtt._handle(DEVICE.up_topic, b"\x00not json")
    assert received == []


def test_partial_reports_preserve_other_components_but_replace_supplied_blocks() -> None:
    mqtt, _, _ = make()

    def report(data):
        mqtt._handle(
            DEVICE.up_topic,
            json.dumps(
                {
                    "method": "getDevSta",
                    "pid": "S1",
                    "code": 200,
                    "data": data,
                }
            ).encode(),
        )

    report({"sensor": {"temp": 21, "humi": 60}, "fan": {"on": 1, "level": 2}})
    sensor_updated = mqtt.states["S1"].dev_updated["sensor"]
    report({"light": {"level": 80}})
    assert mqtt.states["S1"].dev["sensor"] == {"temp": 21, "humi": 60}
    assert mqtt.states["S1"].dev_updated["sensor"] == sensor_updated
    report({"fan": {"level": 0}, "sensors": []})
    assert mqtt.states["S1"].dev["fan"] == {"level": 0}  # no stale on: 1
    report({"sensor": None})
    assert mqtt.states["S1"].dev["sensor"] is None
    assert mqtt.states["S1"].dev["light"] == {"level": 80}


def test_rejected_status_does_not_replace_data_or_refresh_component_age() -> None:
    mqtt, _, _ = make()
    mqtt._handle(
        DEVICE.up_topic,
        json.dumps(
            {
                "method": "getDevSta",
                "pid": "S1",
                "code": 500,
                "data": {"sensor": {"temp": 99}},
            }
        ).encode(),
    )
    assert mqtt.states["S1"].dev is None
    assert mqtt.states["S1"].dev_updated == {}


async def test_request_publishes_on_down_topic() -> None:
    mqtt, client, _ = make()
    await mqtt.request("S1", "getDevSta")
    topic, payload = client.published[0]
    assert topic == "SF/GGS/PS5/API/DOWN/S1"
    assert payload["method"] == "getDevSta"
    assert payload["pid"] == "S1"
    assert payload["uid"] == "42"


async def test_set_component_merges_cached_config() -> None:
    mqtt, client, _ = make()
    mqtt.states["S1"].config = {
        "configFile": {"device": {"blower": dict(BLOWER), "fan": {"mOnOff": 0}}}
    }
    await mqtt.set_component("S1", "blower", {"mOnOff": 1, "mLevel": 40})
    _, payload = client.published[0]
    assert payload["params"]["blower"] == {**BLOWER, "mOnOff": 1, "mLevel": 40}
    assert config_at(mqtt.states["S1"].config, ["device", "blower"])["mLevel"] == 40
    assert config_at(mqtt.states["S1"].config, ["device", "fan"]) == {"mOnOff": 0}


async def test_set_config_outlet_uses_last_key() -> None:
    mqtt, client, _ = make()
    mqtt.states["S1"].config = copy.deepcopy(CONFIG)
    await mqtt.set_config("S1", ["outlet", "O3"], {"mOnOff": 1})
    _, payload = client.published[0]
    assert payload["params"] == {"keyPath": ["outlet", "O3"], "O3": {**O3, "mOnOff": 1}}


def test_is_auth_failure() -> None:
    import aiomqtt
    from aiomqtt.exceptions import MqttConnectError
    from paho.mqtt.packettypes import PacketTypes
    from paho.mqtt.reasoncodes import ReasonCode

    from sfcloud.mqtt import is_auth_failure

    bad_login = ReasonCode(PacketTypes.CONNACK, "Bad user name or password")
    assert is_auth_failure(MqttConnectError(bad_login))
    assert is_auth_failure(aiomqtt.MqttCodeError(5))
    assert not is_auth_failure(aiomqtt.MqttCodeError(7))
    assert not is_auth_failure(aiomqtt.MqttError("network down"))
