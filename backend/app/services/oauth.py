import base64
import hashlib
import json
import secrets

import httpx

from app.config import get_settings

META_API = "https://meta.wikimedia.org/w/api.php"
META_PROFILE = "https://meta.wikimedia.org/w/rest.php/oauth2/resource/profile"


class OAuthError(Exception):
    def __init__(self, message: str, *, status_code: int | None = None, body: str = "") -> None:
        super().__init__(message)
        self.status_code = status_code
        self.body = body


def generate_pkce_pair() -> tuple[str, str]:
    verifier = secrets.token_urlsafe(48)
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest())
        .decode("ascii")
        .rstrip("=")
    )
    return verifier, challenge


async def exchange_code_for_token(code: str, code_verifier: str | None = None) -> dict:
    settings = get_settings()
    data: dict[str, str] = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": settings.wikimedia_oauth_redirect_uri,
        "client_id": settings.wikimedia_oauth_client_id,
    }
    if code_verifier:
        data["code_verifier"] = code_verifier

    headers = {
        "User-Agent": settings.user_agent,
        "Content-Type": "application/x-www-form-urlencoded",
    }
    auth: tuple[str, str] | None = None
    if settings.wikimedia_oauth_client_secret:
        auth = (settings.wikimedia_oauth_client_id, settings.wikimedia_oauth_client_secret)

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            settings.oauth_token_url,
            data=data,
            headers=headers,
            auth=auth,
        )
        if response.status_code >= 400:
            raise OAuthError(
                "Token exchange failed",
                status_code=response.status_code,
                body=response.text,
            )
        return response.json()


def _decode_jwt_payload(access_token: str) -> dict:
    parts = access_token.split(".")
    if len(parts) != 3:
        return {}
    payload = parts[1]
    padding = "=" * (-len(payload) % 4)
    try:
        return json.loads(base64.urlsafe_b64decode(payload + padding))
    except (json.JSONDecodeError, ValueError):
        return {}


def _parse_central_user_id(sub: str | int | None) -> int | None:
    if sub is None:
        return None
    if isinstance(sub, int):
        return sub
    if sub.startswith("mw:"):
        try:
            return int(sub.rsplit(":", 1)[-1])
        except ValueError:
            return None
    try:
        return int(sub)
    except ValueError:
        return None


async def _fetch_username_by_central_id(central_id: int) -> str | None:
    settings = get_settings()
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(
            META_API,
            params={
                "action": "query",
                "meta": "globaluserinfo",
                "guiid": central_id,
                "guiprop": "name|email",
                "format": "json",
            },
            headers={"User-Agent": settings.user_agent},
        )
        response.raise_for_status()
        data = response.json()
        info = data.get("query", {}).get("globaluserinfo", {})
        if info.get("missing") == "":
            return None
        return info.get("name")


async def fetch_identity(access_token: str) -> dict:
    """Resolve Wikimedia user from OAuth2 access token (JWT)."""
    settings = get_settings()
    headers = {
        "User-Agent": settings.user_agent,
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/json",
    }

    profile_error_body = ""
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.get(META_PROFILE, headers=headers)
        if response.status_code == 200:
            data = response.json()
            central_id = _parse_central_user_id(data.get("sub"))
            return {
                "id": central_id,
                "name": data.get("username"),
                "email": data.get("email"),
            }
        profile_error_body = response.text

    claims = _decode_jwt_payload(access_token)
    central_id = _parse_central_user_id(claims.get("sub"))
    if not central_id:
        raise OAuthError(
            "Could not resolve user identity from access token",
            status_code=403,
            body=profile_error_body,
        )

    username = await _fetch_username_by_central_id(central_id)
    if not username:
        raise OAuthError(
            f"Could not resolve username for central user id {central_id}",
            status_code=404,
        )

    return {"id": central_id, "name": username, "email": None}


def build_authorization_url(state: str, *, code_challenge: str) -> str:
    from urllib.parse import urlencode

    settings = get_settings()
    params = {
        "response_type": "code",
        "client_id": settings.wikimedia_oauth_client_id,
        "redirect_uri": settings.wikimedia_oauth_redirect_uri,
        "state": state,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
    }
    return f"{settings.oauth_authorize_url}?{urlencode(params)}"