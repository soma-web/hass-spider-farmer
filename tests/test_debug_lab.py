"""The support probe must not print account/device identifiers or raw payloads."""

from scripts.debug_lab import status_summary


def test_status_summary_only_includes_numeric_actuator_status() -> None:
    data = {
        "pid": "private-device",
        "fan": {"level": 0, "modeType": 13, "uid": 12345, "alias": "private-alias"},
        "blower": {"on": 1, "level": 25, "password": "private-password"},
        "light": {"level": "private-string"},
    }
    assert status_summary(data) == {
        "fan": {"level": 0, "modeType": 13},
        "blower": {"on": 1, "level": 25},
        "light": {},
    }


def test_status_summary_tolerates_missing_or_invalid_components() -> None:
    assert status_summary({"fan": None, "light": "invalid"}) == {
        "fan": {},
        "blower": {},
        "light": {},
    }
