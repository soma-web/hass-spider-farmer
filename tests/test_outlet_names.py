"""Synthetic protocol tests for the captured outlet-name API."""

import pytest
from test_rest import FakeSession, ok

from sfcloud import ApiError, AuthError, SpiderFarmerApi
from sfcloud.outlet_names import outlet_device_type, parse_outlet_names


async def test_read_requires_numeric_device_type_and_keeps_aliases() -> None:
    session = FakeSession(ok({"chap1": "Work light", "chap2": "Fan", "chap6": None}))
    api = SpiderFarmerApi(session, "synthetic-token")
    data = await api.get_socket_names("AABBCCDDEEFF", 5)
    assert session.requests[0]["payload"] == {"deviceType": 5, "deviceSerialnum": "AABBCCDDEEFF"}
    assert parse_outlet_names(data) == {"O1": "Work light", "O2": "Fan"}


async def test_write_sends_one_chap_only_with_unicode() -> None:
    session = FakeSession(ok(None))
    api = SpiderFarmerApi(session, "synthetic-token")
    await api.set_socket_name("AABBCCDDEEFF", 5, 2, "Lüfter – Test")
    request = session.requests[0]
    assert request["url"].endswith("/udm/setSocketCustomizeName/v2")
    assert request["payload"] == {
        "deviceType": 5,
        "deviceSerialnum": "AABBCCDDEEFF",
        "chap2": "Lüfter – Test",
    }


@pytest.mark.parametrize("outlet,name", [(0, "Valid"), (11, "Valid"), (1, " ")])
async def test_invalid_name_request_never_reaches_cloud(outlet: int, name: str) -> None:
    session = FakeSession()
    api = SpiderFarmerApi(session)
    with pytest.raises(ValueError):
        await api.set_socket_name("AABBCCDDEEFF", 5, outlet, name)
    assert session.requests == []


async def test_replaced_rest_session_is_distinguished_from_other_errors() -> None:
    session = FakeSession({"code": "102", "msg": "replaced", "data": None})
    api = SpiderFarmerApi(session)
    with pytest.raises(AuthError):
        await api.get_socket_names("AABBCCDDEEFF", 5)
    session = FakeSession({"code": "101", "msg": "invalid request", "data": None})
    with pytest.raises(ApiError):
        await SpiderFarmerApi(session).set_socket_name("AABBCCDDEEFF", 5, 1, "Test")


def test_only_verified_device_type_is_enabled() -> None:
    assert outlet_device_type("SF-GGS-PS5") == 5
    assert outlet_device_type("SF-GGS-PS10") is None
    assert outlet_device_type("SF-GGS-CB") is None


def test_parser_ignores_metadata_null_and_blank_names() -> None:
    assert parse_outlet_names(None) == {}
    assert parse_outlet_names(
        {"id": 42, "chap1": None, "chap2": "", "chap3": " ", "chap4": "A", "chap5": 7}
    ) == {"O4": "A"}
