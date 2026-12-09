"""
Minte Cloud — OAuth2 stub for Google "account linking".

Google's Smart Home platform REQUIRES an OAuth2 authorization-code flow
before it will send any commands — there's no way to skip this on
Google's side, even for local testing. Real user login/security is
skipped for now per your request, so this stub:

  - auto-approves any linking attempt (no username/password screen)
  - issues the same static token to everyone

THIS IS NOT SAFE FOR PRODUCTION. Anyone who finds your fulfillment URL
could control your switches. Before going live, replace this with real
user accounts (e.g. Firebase Auth) and per-user tokens tied to their
own devices.
"""
import logging
import secrets
from urllib.parse import urlencode

from fastapi import APIRouter, Form, Query
from fastapi.responses import RedirectResponse, JSONResponse

from config import OAUTH_CLIENT_ID, OAUTH_CLIENT_SECRET

log = logging.getLogger("minte_cloud.auth")
router = APIRouter()

# Static test token — every linked account gets this. Replace with real
# per-user issuance once you add a user database.
STATIC_ACCESS_TOKEN = "minte-test-access-token"
STATIC_REFRESH_TOKEN = "minte-test-refresh-token"
STATIC_AUTH_CODE = "minte-test-auth-code"


@router.get("/oauth/authorize")
def authorize(
    client_id: str = Query(...),
    redirect_uri: str = Query(...),
    state: str = Query(""),
    response_type: str = Query("code"),
    scope: str = Query(""),
):
    """
    Google sends the user here (inside a webview) when they tap
    "Link account" in the Google Home app. We skip any login screen
    and immediately redirect back with a fixed auth code.
    """
    if client_id != OAUTH_CLIENT_ID:
        return JSONResponse({"error": "invalid_client"}, status_code=400)

    params = {"code": STATIC_AUTH_CODE, "state": state}
    return RedirectResponse(f"{redirect_uri}?{urlencode(params)}")


@router.post("/oauth/token")
def token(
    grant_type: str = Form(...),
    client_id: str = Form(...),
    client_secret: str = Form(...),
    code: str = Form(None),
    refresh_token: str = Form(None),
    redirect_uri: str = Form(None),
):
    """
    Google calls this server-to-server to exchange the auth code (or a
    refresh token) for an access token.
    """
    if client_id != OAUTH_CLIENT_ID or client_secret != OAUTH_CLIENT_SECRET:
        return JSONResponse({"error": "invalid_client"}, status_code=401)

    if grant_type == "authorization_code":
        if code != STATIC_AUTH_CODE:
            return JSONResponse({"error": "invalid_grant"}, status_code=400)
    elif grant_type == "refresh_token":
        if refresh_token != STATIC_REFRESH_TOKEN:
            return JSONResponse({"error": "invalid_grant"}, status_code=400)
    else:
        return JSONResponse({"error": "unsupported_grant_type"}, status_code=400)

    return {
        "token_type": "bearer",
        "access_token": STATIC_ACCESS_TOKEN,
        "refresh_token": STATIC_REFRESH_TOKEN,
        "expires_in": 3600,
    }


def get_current_user(authorization: str = "") -> str:
    """
    Very simplified bearer-token check for the fulfillment endpoint.
    Returns a fixed "default_user" id since we have no user DB yet.
    """
    if not authorization.startswith("Bearer "):
        return None
    token_value = authorization.removeprefix("Bearer ").strip()
    if token_value != STATIC_ACCESS_TOKEN:
        return None
    return "default_user"
