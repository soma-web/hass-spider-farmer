# Optional dashboard prototype

This is a local Home Assistant Lovelace card, not a released HACS frontend or a
replacement for the integration's device page. It uses live HA states and native
HA cards for controls. Labels follow `hass.language` (the viewer's profile), so
English and German users can see different labels without renaming entities.
Outlet aliases are user text and are preserved verbatim.

## Lab installation

Copy `dashboard-model.mjs` and `spider-farmer-dashboard.mjs` into the lab's
`/config/www/spider-farmer-ui/`. Register
`/local/spider-farmer-ui/spider-farmer-dashboard.mjs?v=5` as a JavaScript module
resource in the dashboard settings. Change the version query when replacing
cached files, then reload the browser. No HA Python restart is required.

Add a manual dashboard with a panel view and this card, substituting your own
registry entity IDs and device ID. Keep the actual mapping in private lab config,
not Git. Optional sensor/fan/outlet keys may be omitted.

```yaml
type: custom:spider-farmer-dashboard
device_id: YOUR_DEVICE_REGISTRY_ID
entities:
  light: light.YOUR_LIGHT
  light_mode: select.YOUR_LIGHT_MODE
  # Optional compatibility bindings; current integrations use the light attribute:
  light_on_time: time.YOUR_START
  light_off_time: time.YOUR_END
  light_schedule_brightness: number.YOUR_BRIGHTNESS
  temperature: sensor.YOUR_AIR_TEMPERATURE
  humidity: sensor.YOUR_HUMIDITY
  vpd: sensor.YOUR_VPD
  soil_temperature: sensor.YOUR_SOIL_TEMPERATURE
  soil_moisture: sensor.YOUR_SOIL_MOISTURE
  soil_ec: sensor.YOUR_SOIL_EC
  ppfd: sensor.YOUR_PPFD
  co2: sensor.YOUR_CO2
  blower: fan.YOUR_EXHAUST
  fan: fan.YOUR_CIRCULATION
  online: binary_sensor.YOUR_CONTROLLER_ONLINE
  outlet_o1: switch.YOUR_OUTLET_1
  outlet_name_o1: text.YOUR_OUTLET_NAME_1
  # Repeat outlet_o2 / outlet_name_o2 through o5 if present.
```

The lab's cloud integration controls the real controller. Opening the daily-window
dialog is local; **Save and activate** calls the existing real schedule action.
No controller action was issued while
checking this prototype. Real schedule-write acceptance is still pending.

The light's `daily_light_window` attribute supplies start/end seconds and target
brightness. The native device page's four advanced light entities start disabled
on new installations; the dashboard form continues to work. HA
keeps those entities accessible behind its disabled-entities counter. Existing
automations that target those individual entities require them to stay enabled.

## Measurements

Sensor cards show the current HA value and open HA's normal more-info/history
dialog. Their icons use HA's native state-icon component, including entity icon
overrides and the sensor's device class. There are no plant profiles, target
comparisons or growing suggestions.

## Verification

Run `./do ui-tests` (Node.js 22+) or `./do tests` (UI plus Python). Model tests cover
both dictionaries and time-window validation. Browser acceptance checks English/German labels,
native controls and the dialog; it does not operate devices. Python coverage
reports exclude this frontend. Browser APIs follow the
[HA custom-card documentation](https://contributors.home-assistant.io/frontend/custom-ui/card/).
