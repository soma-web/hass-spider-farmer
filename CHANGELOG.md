# Changelog

This file records changes in the `meltzow/hass-spider-farmer` fork relative to
upstream 0.1.0. Entries under Unreleased are development changes, not a published
HACS/Marketplace release. The integration version remains 0.1.0 until a release
is prepared.

## Unreleased

### Added

- Sensor icons on the dashboard's measurement cards, using HA's native entity
  icons rather than a separate dashboard icon mapping.
- An optional lab dashboard prototype with English/German frontend labels,
  grouped measurements, digital devices and outlets, and a localized daily-window
  dialog. Its labels follow the current viewer's HA profile language; user outlet
  aliases remain unchanged. This is separate from backend entity naming.
- A basic **Set daily light window** action for PS5: choose start time, end time
  and brightness in HA's native action form. It can create the first daily period,
  supports overnight windows and activates time-window mode only when executed.
  Multiple existing periods and active planting plans are rejected. The
  dashboard form can edit the window after creation. See README for use.
- Cloud outlet names for SF-GGS-PS5 outlets 1–5: read the names from the app,
  edit them through configuration text entities, and refresh explicitly.
  Writes update one outlet only and require a fresh readback. Cached names
  survive restarts; local entity-name overrides and entity IDs are preserved.
- An isolated Docker Home Assistant lab and `./do` commands for setup, starting,
  restarting, stopping, logs, tests, lint and coverage.
- A bounded, read-only `./do debug` MQTT probe that prints selected actuator
  numbers without account identifiers, outlet aliases or raw messages.
- Line and branch coverage reports, including an HTML report. Default pytest
  discovery now includes both protocol and Home Assistant tests.
- Explicit English/German labels for air temperature, relative humidity, CO₂
  and Wi-Fi signal strength. Generated names follow HA's system language;
  explicit user name overrides remain intact.

### Fixed

- The dashboard reads its daily-window summary directly from the light entity.
  The four advanced light configuration entities are disabled by default for
  new installations. Existing users can disable them to collapse the native
  device page without breaking dashboard readback/editing. Outlet names and
  oscillation remain independent.
- Sensors and controls reported after startup are now discovered without a
  restart, retaining existing entity IDs and explicit name overrides. Discovery
  listeners are removed on unload and repeated reports do not create duplicates.
- Partial device reports preserve unrelated component blocks. A supplied block
  replaces its previous snapshot, so explicit null/empty values clear old data
  and a level-only fan report cannot inherit a stale on flag. Live values become
  unavailable after 120 seconds without a report for their component, even if
  the controller keeps sending other messages. Error replies do not refresh age.
- Schedule edits build their patch from a confirmed fresh configuration read;
  changing individual schedule fields before initialization raises a clear error.
- Automatic-mode fan reports with `level` but no `on` no longer produce an
  unknown state when the speed is known. Zero means off, a positive speed
  means on, and an explicit `on` field takes precedence.
- The outlet-name REST request includes the PS5's verified numeric device type.
- Rejected alias REST sessions preserve cached names and do not interrupt the
  independent MQTT connection. Diagnostics redact cloud aliases.

### Validation and limitations

- The light-window test checks the four advanced entities disabled by default
  and verifies that the light still reports and accepts the daily window.
- The dashboard and light-window dialog were checked in English and German in
  the isolated lab. No controller write was performed. The frontend is a manual
  lab installation, not a bundled HACS dashboard.
- Python coverage figures below exclude JavaScript. The two UI tests cover
  dictionary completeness and form validation; they do not prove browser
  rendering or real-device writes.
- 89 Python tests and two UI tests passed on 2026-12-01: 92.9% statement
  coverage and 75.5% branch coverage for integration code. Test framework:
  HA 2026.10.4.
- Alias rename/readback/restore was accepted against a real PS5 in the isolated
  HA 2026.11.1 lab on 2026-11-16. The fan-state correction was checked against
  real level-only reports in the lab on 2026-12-01. These observations do not
  establish physical actuator acceptance for every control.
- After the late-discovery fix, a lab restart on 2026-12-01 restored live
  temperature, humidity, VPD and soil readings under their existing entity IDs.
  No power or lighting-plan command was issued during this acceptance check.
- The new daily-window action passed simulated creation/update, overnight,
  invalid-input, fresh-read and complex-plan protection tests. It has not yet
  been executed against the real controller; no live light plan was changed
  while implementing it.
- PPFD mode selection exists, but a full editor for PPFD targets/periods,
  multi-period light plans and planting stages is not implemented.

## 0.1.0 — upstream baseline

The upstream integration provides cloud MQTT sensor updates, manual outlet/fan/
light controls, light mode selection and existing time-window controls,
diagnostics and one-time cloud history import. Those features are not new work
of this fork.

For subsequent changes, add a short user-visible entry under Unreleased in the
same commit as the change. Record what works and any relevant limitations;
avoid presenting proposals as implemented features.
