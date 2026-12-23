"""Constants for the Spider Farmer integration."""

DOMAIN = "spider_farmer"
MANUFACTURER = "Spider Farmer"

CONF_TOKEN = "token"
CONF_USER_ID = "user_id"
CONF_MQTT_USERNAME = "mqtt_username"
CONF_MQTT_PASSWORD = "mqtt_password"
CONF_DEVICES = "devices"
CONF_HISTORY_IMPORTED = "history_imported"
CONF_OUTLET_NAMES = "outlet_names"

# Fallback poll when the device stops pushing (it normally pushes every ~6 s).
POLL_INTERVAL_SECONDS = 60
# A device counts as offline when nothing arrived for this long.
OFFLINE_AFTER_SECONDS = 120
# How long setup waits for the first status from the cloud.
FIRST_DATA_TIMEOUT_SECONDS = 30
# Wait for the device to answer a config read before sending a command.
COMMAND_TIMEOUT_SECONDS = 10
# Re-read the device config (modes, oscillation, …) so app changes show up.
CONFIG_REFRESH_SECONDS = 300
# How many days of cloud history to import at setup (stops earlier if the cloud has less).
HISTORY_DAYS = 30

# device.light.modeType values, as named in the app
MODE_MANUAL = 0
LIGHT_MODES = {0: "manual", 1: "schedule", 2: "ppfd"}
