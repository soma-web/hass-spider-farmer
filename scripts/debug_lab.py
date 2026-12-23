"""Bounded, read-only MQTT probe using the isolated lab's stored configuration.

No REST login and no setConfigField/power/name commands. Account credentials,
serials, aliases and raw MQTT messages are never printed.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1] / "custom_components/spider_farmer"))

from sfcloud import Device, SpiderFarmerMqtt


def status_summary(data: dict) -> dict:
    """Allow only actuator status numbers, never arbitrary strings/identifiers."""
    return {
        component: {
            key: value
            for key, value in (
                data[component] if isinstance(data.get(component), dict) else {}
            ).items()
            if key in {"on", "level", "modeType"} and isinstance(value, (int, float))
        }
        for component in ("fan", "blower", "light")
    }


async def probe(seconds: int) -> None:
    path = Path("development/private/config/.storage/core.config_entries")
    if not path.exists():
        raise SystemExit("Start ./do dev and configure Spider Farmer in the lab first.")
    entries = json.loads(path.read_text())["data"]["entries"]
    entries = [entry for entry in entries if entry["domain"] == "spider_farmer"]
    if len(entries) != 1:
        raise SystemExit("Expected one Spider Farmer account in the isolated lab.")
    config = entries[0]["data"]

    def received(serial: str | None, message: dict) -> None:
        data = message.get("data")
        if message.get("method") == "getDevSta" and isinstance(data, dict):
            print(
                datetime.now().astimezone().isoformat(timespec="seconds"),
                json.dumps(status_summary(data)),
                flush=True,
            )

    mqtt = SpiderFarmerMqtt(
        config["mqtt_username"],
        config["mqtt_password"],
        config["user_id"],
        [Device.from_api(raw) for raw in config["devices"]],
        on_message=received,
    )
    print(f"Read-only MQTT observation for {seconds}s; no device settings are changed.")
    try:
        await asyncio.wait_for(mqtt.run(), timeout=seconds)
    except TimeoutError:
        print("Observation finished.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=30, choices=range(1, 301), metavar="1..300")
    args = parser.parse_args()
    asyncio.run(probe(args.seconds))
