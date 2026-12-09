"""
Minte Cloud — configuration.

Edit these values (or set them as environment variables) before deploying.
"""
import os

# --- MQTT ---
MQTT_BROKER = os.getenv("MQTT_BROKER", "broker.emqx.io")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_CLIENT_ID = os.getenv("MQTT_CLIENT_ID", "minte-cloud-server")

# Command topic your firmware listens on (confirmed from reconnectMQTT()'s
# subscribe list: smartSwitch/app/cmd1..cmd4). NOTE: your firmware does NOT
# currently subscribe to a "smartSwitch/all/command" topic, so that path has
# been removed — add a subscribe for it in the firmware first if you want it.
MQTT_TOPIC_CHANNEL_CMD_TEMPLATE = "smartSwitch/app/cmd{channel}"

# Status topic, confirmed from your ESP12F firmware (publishRelayState()).
# NOTE: this topic is per-CHANNEL, not per-device — "status1".."status4" are
# shared across every physical switch you own. The device_id that disambiguates
# which physical unit sent it lives inside the payload: "ID:{device_id}:ON|OFF".
MQTT_TOPIC_STATUS_TEMPLATE = "smartSwitch/esp/status{channel}"
MQTT_STATUS_CHANNELS = [1, 2, 3, 4]

# --- OAuth (STUB — see auth.py) ---
# These must match what you register in the Google Actions Console.
OAUTH_CLIENT_ID = os.getenv("OAUTH_CLIENT_ID", "minte-cloud-client")
OAUTH_CLIENT_SECRET = os.getenv("OAUTH_CLIENT_SECRET", "minte-cloud-secret")
# Google requires this to redirect back after login — set in Actions Console.
OAUTH_REDIRECT_ALLOWLIST = os.getenv("OAUTH_REDIRECT_ALLOWLIST", "").split(",")

# --- Google HomeGraph (optional, for real-time state reporting) ---
# Leave blank until you're ready to wire this up — see README.
GOOGLE_HOMEGRAPH_API_KEY = os.getenv("GOOGLE_HOMEGRAPH_API_KEY", "")

# --- Device store ---
DEVICES_FILE = os.getenv("DEVICES_FILE", "devices.json")
