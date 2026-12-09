"""
Minte Cloud — Google Smart Home fulfillment webhook.

This is the endpoint you register in the Actions Console as your
"Fulfillment URL". Google calls it with one of four intents:

  SYNC       -> "what devices does this user have?"
  QUERY      -> "what's the current state of these devices?"
  EXECUTE    -> "turn this device on/off"
  DISCONNECT -> "user unlinked their account, clean up if needed"
"""
import logging
from fastapi import APIRouter, Request, Header
from fastapi.responses import JSONResponse

import devices_store
import mqtt_client
from auth import get_current_user

log = logging.getLogger("minte_cloud.smarthome")
router = APIRouter()


def _device_to_sync_payload(d: dict) -> dict:
    return {
        "id": d["id"],
        "type": "action.devices.types.SWITCH",
        "traits": ["action.devices.traits.OnOff"],
        "name": {"name": d["name"]},
        "willReportState": False,  # flip to True once HomeGraph push is wired up
        "deviceInfo": {
            "manufacturer": "Minte",
            "model": "smart-switch",
        },
    }


@router.post("/fulfillment")
async def fulfillment(request: Request, authorization: str = Header(default="")):
    user = get_current_user(authorization)
    if not user:
        return JSONResponse({"error": "unauthorized"}, status_code=401)

    body = await request.json()
    request_id = body.get("requestId")
    inputs = body.get("inputs", [])
    intent = inputs[0].get("intent") if inputs else None

    if intent == "action.devices.SYNC":
        return _handle_sync(request_id, user)

    if intent == "action.devices.QUERY":
        payload = inputs[0].get("payload", {})
        return _handle_query(request_id, payload)

    if intent == "action.devices.EXECUTE":
        payload = inputs[0].get("payload", {})
        return _handle_execute(request_id, payload)

    if intent == "action.devices.DISCONNECT":
        return JSONResponse({})

    return JSONResponse({"error": "unsupported intent"}, status_code=400)


def _handle_sync(request_id, user):
    devices = [_device_to_sync_payload(d) for d in devices_store.list_devices()]
    return {
        "requestId": request_id,
        "payload": {
            "agentUserId": user,
            "devices": devices,
        },
    }


def _handle_query(request_id, payload):
    result = {}
    for dev in payload.get("devices", []):
        google_id = dev["id"]
        on = devices_store.get_state(google_id)
        result[google_id] = {"online": True, "on": on}
    return {"requestId": request_id, "payload": {"devices": result}}


def _handle_execute(request_id, payload):
    command_results = []

    for command in payload.get("commands", []):
        device_ids = [d["id"] for d in command.get("devices", [])]

        for execution in command.get("execution", []):
            cmd = execution.get("command")
            params = execution.get("params", {})

            if cmd == "action.devices.commands.OnOff":
                want_on = params.get("on", False)
                action = "ON" if want_on else "OFF"

                ids_ok, ids_failed = _execute_onoff(device_ids, action, want_on)

                if ids_ok:
                    command_results.append({
                        "ids": ids_ok,
                        "status": "SUCCESS",
                        "states": {"on": want_on, "online": True},
                    })
                if ids_failed:
                    command_results.append({
                        "ids": ids_failed,
                        "status": "ERROR",
                        "errorCode": "deviceOffline",
                    })
            else:
                command_results.append({
                    "ids": device_ids,
                    "status": "ERROR",
                    "errorCode": "functionNotSupported",
                })

    return {"requestId": request_id, "payload": {"commands": command_results}}


def _execute_onoff(google_ids: list[str], action: str, want_on: bool) -> tuple[list[str], list[str]]:
    """
    Sends ON/OFF over MQTT. A regular switch id sends one command to its
    channel. A "group" device (e.g. the "All Switches" entry in devices.json)
    is not a real channel — it fans out to each member's channel one by one,
    as separate smartSwitch/app/cmd{N} publishes. Nothing changes on the
    firmware side.
    """
    ids_ok, ids_failed = [], []

    for google_id in google_ids:
        device = devices_store.get_device(google_id)
        if not device:
            ids_failed.append(google_id)
            continue

        if device.get("type") == "group":
            all_ok = True
            for member_id in device.get("members", []):
                member = devices_store.get_device(member_id)
                if not member:
                    all_ok = False
                    continue
                try:
                    mqtt_client.send_command(
                        device_id=member["device_id"],
                        channel=member["channel"],
                        action=action,
                    )
                    devices_store.set_state(member_id, want_on)
                except Exception:
                    log.exception("Failed to send command for group member %s", member_id)
                    all_ok = False
            devices_store.set_state(google_id, want_on)
            (ids_ok if all_ok else ids_failed).append(google_id)
            continue

        try:
            mqtt_client.send_command(
                device_id=device["device_id"],
                channel=device["channel"],
                action=action,
            )
            devices_store.set_state(google_id, want_on)
            ids_ok.append(google_id)
        except Exception:
            log.exception("Failed to send command for %s", google_id)
            ids_failed.append(google_id)

    return ids_ok, ids_failed
