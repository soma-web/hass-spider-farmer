# Spider Farmer for Home Assistant

<img src="https://raw.githubusercontent.com/soma-web/hass-spider-farmer/main/custom_components/spider_farmer/brand/icon.png" alt="Spider Farmer integration icon" width="128" align="right">

Unofficial Home Assistant integration for Spider Farmer grow controllers
(tested with the GGS controller **SF-GGS-PS5**, firmware 3.14). It talks to the
Spider Farmer cloud – the same REST API and MQTT broker the official app uses.

*Not affiliated with or endorsed by Spider Farmer.*

This development fork adds to upstream 0.1.0. See [CHANGELOG.md](CHANGELOG.md)
for the improvements, validation and current limits.

## Features

| Entity | What |
|---|---|
| Sensors | Temperature, humidity, VPD, PPFD, CO2, soil temperature / moisture / EC (only what your controller reports; per-probe sensors when several soil probes are connected) |
| Switches | Power strip outlets 1–5 |
| Fans | Exhaust fan (1–100 %), circulation fan (10 levels, oscillation on/off) |
| Number | Circulation fan oscillation level (0–10) |
| Light | Grow light brightness, light mode (manual / time window / PPFD), time window: on and off time, duration, target brightness, sunrise/sunset |
| Diagnostics | Connectivity, Wi-Fi signal, uptime |

- **No Bluetooth bridge needed**: no ESP32 or Bluetooth proxy near the
  controller – Home Assistant connects to the Spider Farmer cloud directly, so
  it works wherever your controller is online.
- **Push updates**: the controller reports its state every few seconds over MQTT.
- **History import**: on first setup, up to 30 days of cloud sensor history are
  imported into Home Assistant's long-term statistics.

## Installation

### Marketplace (Home Assistant 2026.11 and later, recommended)

1. *Settings → Marketplace* → **Add from link** (top right) → enter
   `https://github.com/soma-web/hass-spider-farmer` and select **Add**
   (choose *Integration* as type if asked). Adding a link requires connecting
   the Marketplace to GitHub once.
2. Open **Spider Farmer** → **Install**. No restart is needed; the setup opens
   right away.

### HACS (Home Assistant 2026.10)

1. HACS → ⋮ → *Custom repositories* → add
   `https://github.com/soma-web/hass-spider-farmer` as *Integration*.
2. Download **Spider Farmer** and restart Home Assistant.

### Manual

Copy `custom_components/spider_farmer` into your Home Assistant
`config/custom_components/` folder and restart.

## Setup

*Settings → Devices & services → Add integration → Spider Farmer*, enter the
e-mail address of your Spider Farmer account and then the login code you receive
by e-mail. This signs you out of the phone app once – see below.

## Good to know

- **You are signed out of the Spider Farmer phone app once.** The cloud allows
  only one app session per account, so the login during setup ends the session
  on your phone. Simply log in to the app again afterwards – the integration
  keeps working, because after setup it only needs the MQTT connection, which
  is not affected. (Only the history import at setup needs the fresh login.)
- **Controls behave like manual control in the app** (`mOnOff` / `mLevel`). If a
  component runs on a schedule or cycle in the app, the controller may override
  manual changes. The raw controller mode is shown as the `mode_type` attribute.
- **Light**: switching or dimming it puts the light into manual mode, like in the
  app; the time window no longer runs until you set *Light mode* back to *Time window*.
  [`examples/lighting-card.yaml`](examples/lighting-card.yaml) is a dashboard card
  with all light settings.
- Before every command the current configuration is read from the controller,
  so changes made in the app are not overwritten.
- The MQTT broker uses a self-signed certificate, so certificate verification is
  disabled for that connection (as in the official app).
- This is based on reverse engineering of the app; Spider Farmer may change
  their cloud at any time.

## Simple daily light window (PS5)

In **Developer tools → Actions**, choose **Spider Farmer: Set daily light window**
(`spider_farmer.set_daily_light_schedule`). Select the controller's light, then
enter **start time**, **end time** and **brightness** (1–100%). Executing the action
saves the window for every day and activates time-window mode. It can therefore
change the light immediately. Times use the controller's local clock.

End before start means overnight, for example 18:00–06:00. Equal times are
rejected to avoid an ambiguous zero-/24-hour window. The action can create the
first window even if none was returned during setup. Subsequent changes can
use the same action or the dashboard's light-window form. The individual Light
on/off, target-brightness and fade entities are disabled by default on new
installations and can be enabled in the entity registry if needed. A new window
has no sunrise/sunset fade; an existing
window retains its fade and other unrelated light settings.

This basic form accepts at most one existing window and no active planting plan;
more complex plans remain in the official app. It is not a PPFD editor. The action
is tested with simulated devices; physical acceptance of the new schedule write
is still pending. No new schedule is activated automatically on installation.

## Support

If you find this integration useful, you can support its development:

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/A4Y829KJC5)

## Development

On Linux/WSL, use the repository's command runner:

```bash
./do dev        # initialize config once and start HA at http://127.0.0.1:18124
./do setup      # once: install test tools in .venv (Python 3.14 required)
./do tests      # library + Home Assistant tests; no running HA/cloud needed
./do coverage   # line/branch report + htmlcov/index.html
./do check      # lint, formatting checks and all tests
./do help
```

See [development/README.md](development/README.md) for restart/stop commands,
isolation, test versions and coverage details. Run `./do` (Bash reserves `do`).

The protocol library `custom_components/spider_farmer/sfcloud/` has no Home
Assistant dependency and can be developed on any OS:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install aiohttp "aiomqtt>=2.0.0" cryptography pytest pytest-asyncio ruff
pytest tests      # library tests only
ruff check .
```

`scripts/sf_cli.py` talks to real hardware (`login`, `devices`, `status`, `watch`,
`set`, `history`, `call`); run it with `--help`.

The older native WSL helper below remains available as an alternative to the
Docker lab. Home Assistant tests (`tests_ha/`) need Linux/WSL2 and Python 3.14:

```bash
uv venv --python 3.14 ~/ha-test
uv pip install --python ~/ha-test/bin/python pytest-homeassistant-custom-component "aiomqtt>=2.0.0"
~/ha-test/bin/python -m pytest tests tests_ha

# Dev instance on http://localhost:8123 with this repo linked in
# (needs build-essential and Home Assistant in ~/ha-dev/.venv)
bash scripts/ha-dev.sh
```


## License

[MIT](LICENSE) © soma-web
