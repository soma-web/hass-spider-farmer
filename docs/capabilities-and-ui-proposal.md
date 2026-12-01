# Capabilities, naming UX and firmware discovery

Research date: 2026-11-16. Upstream still points to
`578676dcb37e0bd230b7fee950d927dfb0f7c376` (integration version 0.1.0).
The production installation uses its restored original files; the candidate and
its real alias acceptance run are isolated in HA Container 2026.11.1.
This document proposes changes; it does not implement the proposals or start OTA.

## A smaller interface for occasional renaming

The existing switch already has a native HA name editor: select the outlet's label,
open Settings in its more-info view, and edit Name. This was inspected in the local
lab without saving. The device-level pencil edits the controller's HA device name;
it is not a cloud-controller rename action. Neither editor currently writes a Spider
Farmer alias. In the candidate, a local entity-name override intentionally wins over
the cloud alias used as the entity's original name.

Recommendation:

1. Use the existing entity editor for occasional HA-only renames.
2. Offer one explicit integration option to mirror outlet-name edits to Spider
   Farmer. Keep the normal HA-only behavior when that option is off.
3. With mirroring enabled, observe actual user-name changes with the public
   `Entity.async_registry_entry_updated` callback, schedule the REST write, read
   it back, and update the alias cache. Preserve both entity ID and unique ID.
4. Ignore registry changes caused by our own original-name refresh, icons, areas,
   enable/disable operations and initial registration. Treat clearing a local
   override as returning to the cloud default, not as writing an empty cloud alias.
5. Make confirmed cloud aliases the displayed default again, so a subsequent app
   refresh can update the display. Guard the resulting registry events against loops.
6. Handle replaced REST sessions through the existing reauth flow. A native registry
   save cannot await a cloud transaction: queued work needs clear failure reporting
   and an explicit rollback/retention policy, not an unqualified success claim.
7. Once that behavior is tested, the five text entities can become advanced controls,
   disabled by default on fresh setups. Existing installations require a deliberate
   migration/user choice; changing a default flag does not hide existing entities.

This reuses HA's familiar editor without maintaining a custom frontend dialog. The
tradeoff is medium implementation effort for asynchronous failure handling and
feedback-loop prevention. The existing text entities remain a correct device-setting
interface and a useful development fallback; they are simply noisy for this use case.
An options flow fits the *mirroring behavior* option. Device aliases themselves are
remote device state, so they should not merely be saved as local `entry.options`.

Logical child devices are available in HA 2026.11.1, but creating five additional
device pages solely to obtain a pencil is unnecessary. Separate physical RJ
accessories are a better reason to register additional devices.

Primary references:

- Native entity editing: https://www.home-assistant.io/docs/configuration/customizing-devices/
- Supported registry callback in the exact HA version:
  https://github.com/home-assistant/core/blob/2026.11.1/homeassistant/helpers/entity.py#L1588
- Options flows: https://developers.home-assistant.io/docs/config_entries_options_flow_handler/
- Entity/device metadata: https://developers.home-assistant.io/docs/entity_registry_index/
- Device relationships: https://developers.home-assistant.io/docs/device_registry_index/

## Current implementation versus observed protocol

"Implemented" below means source support, not a physical acceptance test of every
actuator. Only the alias round trip has the real-device acceptance described in the
companion TEST-REPORT.md. Captured MQTT writes are not attributed to a specific
publisher, and an acknowledgement does not establish the physical effect.

| Capability | Upstream 0.1.0 | Candidate / additional evidence |
| --- | --- | --- |
| Live sensor values | Temperature, humidity, VPD, soil temperature/moisture/EC; PPFD/CO2 only when present; individual soil probes | Captured getDevSta supports the state model; no new sensor UI added |
| Outlets O1–O5 | Manual on/off; raw mode attribute | Alias read/write added and live verified. More schedule/cycle/watering fields occur in getConfigFile, but lack a complete UI and verified value semantics |
| Exhaust/circulation fans | Power, speed, oscillation; oscillation level | Config includes additional maxSpeed, closeCO2, natural and time/cycle blocks; those are not complete exposed controls |
| Light | Power, brightness, manual/schedule/PPFD mode; first time window, target brightness and fade time | light2 and more schedule/PPFD/plant-stage structures are visible; first-light mode selection is not full support for all those settings |
| History | One-time cloud history import, up to 30 days, hourly statistics | REST getDeviceTHPData observed; this is read/history access, not a new control |
| Outlet aliases | No HA alias entities; old helper omitted deviceType | deviceType 5, chap1–chap5 read/write, fresh readback, restore, identity/cache and diagnostics checks passed |
| Environment targets | No dedicated target UI | setConfigField target block observed: day/night temperature, humidity, CO2, deadbands and day period |
| Calibration | No dedicated calibration UI | setConfigField calibration block observed: temp, humi, co2, ppfd; physical correctness not accepted |
| Alarms / controller preferences | No complete UI | getConfigFile includes threshold blocks plus screen-off, buzzer, alarm-tone and clock fields; corresponding writes not established by this capture |
| Device operation log | Not exposed | getDevOpLog traffic observed; needs its own event/log presentation and semantics |
| Planting templates / stages | Not exposed | REST getPlantSysTemList and getTemplateList; MQTT configFile.plan has stage/target/light structures. Applying/editing a complete plan is not verified |
| Controller firmware | Device-info version from sys.ver, hardware from sys.hwver | REST getDeviceUpInfo provides candidate version, size, checksum, download URL and release information |
| RJ accessory firmware | No separate accessory registry/update entities | getGGSDev gives accessory identity/type/fw/hw; getUpRjDevice checks update availability in a batch |
| Firmware installation | Not implemented | No OTA start command, transfer contract, progress or completed upgrade captured |

The generated documents cover seven observed REST paths and six MQTT methods
represented by sixteen message variants. They do not exhaust the API: e.g. the
existing library's authentication/room/device-list functions were not all present
in the app capture used to generate OpenAPI. Generic call/set helpers do not make
every endpoint or configuration block a supported end-user feature.

## Firmware evidence from the 2026-11-13 capture

These are historical observations, not a fresh availability check on research day.
Values below are device-type/version metadata; no unique accessory identities or
account values are included.

| Device/type | Installed firmware | Hardware | Update information observed |
| --- | --- | --- | --- |
| SF-GGS-PS5 controller | 3.14 | S-ZC5-V2.5 | getDeviceUpInfo returned version 3.14 with file metadata; no newer version established |
| RJ type 43522 (0xAA02) | 2.1 | 4.0 | needUp false; new-version fields null |
| RJ type 43535 (0xAA0F) | 2.1 | 1.0 | needUp false; new-version fields null |
| RJ type 43521 (0xAA01) | 2.2 | 2.0 | needUp false; new-version fields null |

The three RJ versions agree between MQTT getGGSDev and the REST check's request/
response. Mapping these type codes to the exact accessory models still needs
independent verification. Do not identify an accessory merely by an arbitrary
outlet alias, and do not assign its firmware to a plain outlet-connected appliance.

Observed operations:

- MQTT `getGGSDev`: data.list items contain devID, typeCode, uartNum, slaveId,
  fwVersion and hwVersion. Use stable accessory identity for registry linkage.
- POST `dua/getDeviceUpInfo/v2`: request contains deviceSerialnum; response includes
  ver, len, md5, url and updateInfo. A returned file is not an installation command
  or proof that its version is newer than the installed one.
- POST `dua/getUpRjDevice/v2`: argsList contains rjDeviceTypeCode, rjFwVersion,
  rjHwVersion and the controller identity. Results include needUp and nullable
  upRjFwVersionNum/Url/Desc fields. Only the no-update case was observed.

The original app APK also contains controller/sub-device upgrade UI strings and
identifiers such as firmwareUpgrade, sub_device_upgrade and otaCode. Those are
static leads, not a verified network method or request schema. No firmware file
was downloaded or installation triggered for this research.

## Recommended next firmware step

Register actual RJ accessories as devices linked through the controller, once their
identity/type mapping is established. Give each its own sw_version and hw_version.
Keep logical outlet names distinct from physical accessory identity.

Then add read-only firmware/update visibility using the observed checks. Home
Assistant's `UpdateEntity` supports installed_version, latest_version and release
information without enabling `UpdateEntityFeature.INSTALL`. Add INSTALL only when
the real start/transfer/progress/result contract is understood and tested with an
appropriate update. Null/unknown availability must not become a false "up to date".
Parse versions as versions, not floats. Share one batched accessory check instead
of making every entity fetch independently; handle expired REST auth separately
from the healthy MQTT connection.

Primary reference: https://developers.home-assistant.io/docs/core/entity/update/

Recommended order: native-name UX with explicit optional mirroring; accessory
inventory/version display; read-only update availability; OTA installation research
after that. The latter remains a substantially larger and unverified protocol task.
