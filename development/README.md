# Isolated Home Assistant container lab

This lab runs the candidate with Home Assistant 2026.11.1 at
http://127.0.0.1:18124. It uses an independent configuration/database, a read-only
mount of this checkout's integration, two CPUs and a 2 GiB memory limit. There is
no host networking, privileged mode, Docker socket, USB/DBus mount or automatic
LAN discovery. No production HA files or credentials are mounted.

From the repository root (Linux/WSL, Docker with Compose):

```sh
./do dev
./do logs --tail=50
```

`./do dev` creates `development/private/config/configuration.yaml` from the
template only when it is missing. Repeated starts preserve your existing config,
onboarding, login and database. Open http://127.0.0.1:18124 after startup.
You can still use `docker compose` directly from `development/`.

Complete local onboarding, then add Spider Farmer with the existing email-code
login flow. The fresh lab config and credentials stay under `private/`, which is
ignored by Git and excluded from the developer handoff. Do not copy that directory
into an issue, repository, ZIP or support report. Alias values are personal data too.

The container isolates HA software and local state. Its cloud connection still
addresses the real controller: real outlet-power services would affect hardware,
and cloud alias writes affect the real app account. For the alias acceptance test,
read every name, save the originals privately, rename only one channel, read back,
restore in a finally step and verify all channels. Do not issue power services.
Another REST login may replace the app session; MQTT credentials are independent.

After editing integration Python, restart only this lab:

```sh
./do restart
```

Stop it without deleting private state:

```sh
./do stop
```

## Tests and coverage

The Docker lab and automated tests are independent. Tests use synthetic data,
mock REST responses and an in-memory MQTT broker; no Spider Farmer login or
running lab is needed. From the repository root:

```sh
./do setup                  # once: Python 3.14 + venv/pip required, downloads tools
./do tests                  # library AND HA tests (also the default for pytest)
./do ui-tests               # UI model/translation tests only; Node.js 22+ required
./do tests -k outlet        # filter tests
./do tests tests_ha/test_outlet_names.py
./do coverage               # all tests, line + branch coverage
./do lint                   # ruff + formatting check
./do check                  # lint + formatting + all tests
```

Commands use the project's `.venv`; activating it is optional. `./do setup`
can be repeated to install the versions in `requirements-test.txt`. The pinned
HA test framework uses HA 2026.10.4; interactive acceptance uses HA 2026.11.1 in
Docker. Passing tests do not establish compatibility with every HA version.

`tests`, `check` and `coverage` also run the two JavaScript UI model tests and a
dashboard syntax check. Node.js 22+ must be installed separately; no npm packages
are needed. Pytest arguments filter only Python tests. Direct `pytest` runs Python
tests only. The coverage percentages below do not include JavaScript.

Coverage prints missing lines and branches and writes `htmlcov/index.html`,
`coverage.xml` and `coverage.json` (all ignored by Git). It measures integration
code, including the embedded protocol library; it does not measure scripts,
test code, or physical hardware behavior. Passing coverage is not proof of
app feature parity. No minimum coverage threshold is enforced yet.

Measured on 2026-12-01 with the pinned test environment: 88 tests passed,
1,120/1,206 statements covered (92.9%), and 160/212 branches covered (75.5%).
Coverage.py's combined line/branch score is 90.3%. The outlet-name parser,
text entities and refresh button each reach 100%; alias-related failure paths
in the shared coordinator remain partly uncovered. Other gaps include MQTT
reconnects, timeouts and some actuator/error paths. The four command-runner tests
check initialization, preservation of existing config/state, failed starts and
argument handling with a simulated Docker executable; shell code is not part
of the Python coverage percentage.

For GitHub CI, use the same setup, lint and coverage commands and upload the
coverage reports as an artifact. HACS and hassfest validation are separate CI jobs.
`./do format` applies Python formatting; `./do help` lists all commands.

## Diagnosing fan state and entity names

`./do debug --seconds 30` opens a separate MQTT connection using only the isolated
lab's stored credentials. It sends status/configuration read requests, observes
actuator reports for the specified interval and disconnects. It performs no REST
login, power commands or configuration writes. Only numeric on/level/modeType
values are printed; account identifiers, aliases and raw messages are omitted.
Run it after configuring Spider Farmer in the lab. `./do logs --tail=100` also
shows Home Assistant's logs; those general logs are not automatically redacted.

The PS5 can report automatic-mode fan status with `level` but no `on` field.
The fan entities use that speed as a fallback (0 = off, positive = on), while
honoring an explicit `on` field. Missing both remains unknown; configuration
setpoints are not used to invent an actual running state.

Startup reports need not include all sensors and actuators. Each platform tracks
new capabilities as status arrives and registers them once; existing registry IDs
and user name overrides survive a reload. Partial `getDevSta` reports update the
supplied top-level component snapshots, preserving unrelated components. Nested
blocks are not deep-merged: explicit null/empty blocks clear old values and an
omitted `on` inside a new fan block does not reuse an old on flag. Live sensor,
probe, light, fan and outlet state is unavailable after 120 seconds without its
own component report; other MQTT traffic cannot make that cached value fresh.
Configuration controls and computed light-window duration are not live readings.

Entity names use Home Assistant's **system language** when loaded, not a separate
language selector per sensor. German and English translations are included;
humidity is `Luftfeuchtigkeit` in German. Change HA's system language and reload
the integration/restart the lab to update generated names. Existing entity IDs
and explicit local name overrides are retained. The frontend profile language
alone does not translate these generated backend entity names per viewer.

## Light modes: current limits

`Time window` controls lighting hours; the existing entities edit the first
`timePeriod` entry (on/off times, target brightness, sunrise/sunset duration).
They are registered for a reported light but disabled by default; when enabled,
their values are unknown until a window exists.
Use the **Set daily light window** action to create the first window with all
three values at once, as described in the main README. Individual controls show
a clear initialization error if no window has been created; they do not silently
ignore edits. Both the basic action and subsequent edits use a fresh configuration
read, preserving unrelated app settings. The basic action rejects multiple
periods and active planting plans. Its real-device schedule-write acceptance is
still pending; automated tests exercise simulated devices only.

On new installations, Light on/off, Light target brightness and Light
sunrise/sunset start disabled. HA groups them behind its disabled-entities
counter. Existing installations retain their registry choices; to clean up an
existing device page, disable only those four entities in their settings. The
custom dashboard reads the light's `daily_light_window` attribute instead, so
its summary and form do not depend on them. Keep them enabled if existing
automations target them. Outlet-name fields and fan oscillation stay available.

`PPFD` is photosynthetic photon flux density in µmol/m²/s, not lighting hours.
The integration exposes the PPFD mode selector but not a full editor for PPFD
targets/periods or minimum/maximum brightness. Configure those settings in the
official app for now. A recorded protocol field alone does not establish a safe,
complete write contract. A PPFD measurement is shown only when the controller
reports it; do not assume every connected setup has a PPFD sensor.

Use `./do` rather than bare `do`: `do` is a reserved word in Bash. No global
installation or shell configuration is needed. A Makefile or justfile would
provide similar shortcuts; this small dispatcher only needs Bash.

The image is pinned by version and manifest digest for reproducibility.
The official container installation reference is
https://www.home-assistant.io/installation/linux/ . This minimal cloud-only lab
intentionally omits the optional host integrations shown in the general guide.
