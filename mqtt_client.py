"""
Minte Cloud — MQTT bridge.

Publishes commands in your existing format:
    topic   = f"smartSwitch/app/cmd{switch_channel}"
    message = f"ID:{device_id}:{action}"

and (optionally) listens for status updates from the switch so QUERY
can report real state instead of just "whatever we last commanded".
"""
import logging
import paho.mqtt.client as mqtt

from config import (
    MQTT_BROKER,
    MQTT_PORT,
    MQTT_CLIENT_ID,
    MQTT_TOPIC_CHANNEL_CMD_TEMPLATE,
    MQTT_TOPIC_STATUS_TEMPLATE,
    MQTT_STATUS_CHANNELS,
)
import devices_store

log = logging.getLogger("minte_cloud.mqtt")

_client: mqtt.Client | None = None

# Reverse lookup: "smartSwitch/esp/status1" -> 1, built once at import time.
_STATUS_TOPIC_TO_CHANNEL = {
    MQTT_TOPIC_STATUS_TEMPLATE.format(channel=ch): ch for ch in MQTT_STATUS_CHANNELS
}


def _on_connect(client, userdata, flags, rc, properties=None):
    if rc == 0:
        log.info("Connected to MQTT broker %s:%s", MQTT_BROKER, MQTT_PORT)
        # These status topics are shared across ALL physical switches (the
        # firmware doesn't scope them by device_id), so we subscribe to the
        # fixed 4 channel topics once, not per device.
        for topic in _STATUS_TOPIC_TO_CHANNEL:
            client.subscribe(topic)
            log.info("Subscribed to %s", topic)
    else:
        log.error("MQTT connect failed, rc=%s", rc)


def _on_message(client, userdata, msg):
    """
    Matches your firmware's publishRelayState():
        topic   = "smartSwitch/esp/status{channel}"
        message = "ID:{device_id}:{ON|OFF}"
    The channel comes from the topic; the device_id comes from the payload,
    since the topic alone doesn't distinguish between physical switches.
    """
    try:
        payload = msg.payload.decode().strip()
        log.info("MQTT message on %s: %s", msg.topic, payload)

        channel = _STATUS_TOPIC_TO_CHANNEL.get(msg.topic)
        if channel is None:
            return

        parts = payload.split(":")
        if len(parts) >= 3 and parts[0] == "ID":
            device_id, state = parts[1], parts[2]
            google_id = f"{device_id}-{channel}"
            devices_store.set_state(google_id, state.upper() == "ON")
    except Exception:
        log.exception("Failed to parse status message")


def start():
    global _client
    _client = mqtt.Client(client_id=MQTT_CLIENT_ID, callback_api_version=mqtt.CallbackAPIVersion.VERSION2)
    _client.on_connect = _on_connect
    _client.on_message = _on_message
    _client.connect(MQTT_BROKER, MQTT_PORT, keepalive=60)
    _client.loop_start()


def stop():
    if _client:
        _client.loop_stop()
        _client.disconnect()


def send_command(device_id: str, channel: int, action: str) -> None:
    """
    action: "ON" or "OFF" (adjust to whatever your firmware expects).
    Publishes to the per-channel command topic. Falls back to nothing
    fancy — mirrors exactly what your existing publisher script does.
    """
    if _client is None:
        raise RuntimeError("MQTT client not started — call mqtt_client.start() first")

    topic = MQTT_TOPIC_CHANNEL_CMD_TEMPLATE.format(channel=channel)
    message = f"ID:{device_id}:{action}"
    _client.publish(topic, message)
    log.info("Published to %s: %s", topic, message)
