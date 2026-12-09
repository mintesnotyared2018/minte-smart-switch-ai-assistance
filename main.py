"""
Minte Cloud — entrypoint.

Run locally with:
    uvicorn main:app --reload --port 8000

Then expose it publicly for Google to reach (Google requires HTTPS):
    ngrok http 8000

See README.md for full setup + Actions Console configuration steps.
"""
import logging
from fastapi import FastAPI

import mqtt_client  
from auth import router as auth_router
from smarthome import router as smarthome_router

logging.basicConfig(level=logging.INFO)

app = FastAPI(title="Minte Cloud")

app.include_router(auth_router)
app.include_router(smarthome_router)


@app.on_event("startup")
def startup():
    mqtt_client.start()


@app.on_event("shutdown")
def shutdown():
    mqtt_client.stop()


@app.get("/health")
def health():
    return {"status": "ok"}

# https://glade-gradient-sapling.ngrok-free.dev/health 
# --- Manual test helper (not part of the Google flow) ---
@app.post("/test/command/{google_device_id}/{action}")
def test_command(google_device_id: str, action: str):
    """
    Quick manual trigger, e.g.:
      curl -X POST http://localhost:8000/test/command/MINTE-F9E07BCCA4-1/ON
    Bypasses Google entirely — lets you confirm MQTT publishing works
    before touching the Actions Console at all.
    """
    import devices_store
    device = devices_store.get_device(google_device_id)
    if not device:
        return {"error": "unknown device"}
    mqtt_client.send_command(device["device_id"], device["channel"], action.upper())
    devices_store.set_state(google_device_id, action.upper() == "ON")
    return {"status": "sent", "device": device, "action": action.upper()}
