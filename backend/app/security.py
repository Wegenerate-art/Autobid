from dataclasses import dataclass
from typing import Any
from urllib.error import URLError

import jwt
from fastapi import HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import InvalidTokenError, PyJWKClient, PyJWKClientConnectionError

from app.config import get_settings


bearer_scheme = HTTPBearer(auto_error=False)
_jwks_clients: dict[str, PyJWKClient] = {}


@dataclass(frozen=True)
class AuthContext:
    user_id: str
    session_id: str | None
    claims: dict[str, Any]


def _jwks_client(url: str) -> PyJWKClient:
    if url not in _jwks_clients:
        _jwks_clients[url] = PyJWKClient(url, cache_keys=True, lifespan=300, max_cached_keys=16)
    return _jwks_clients[url]


def _token_from_request(request: Request, credentials: HTTPAuthorizationCredentials | None) -> str | None:
    if credentials and credentials.scheme.lower() == "bearer" and credentials.credentials:
        return credentials.credentials
    cookie_token = request.cookies.get("__session")
    return cookie_token or None


def _decode_clerk_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    decode_kwargs: dict[str, Any] = {
        "algorithms": ["RS256"],
        "options": {"require": ["exp", "nbf", "iat", "sub"], "verify_aud": bool(settings.clerk_jwt_audience)},
        "leeway": 5,
    }
    if settings.clerk_jwt_audience:
        decode_kwargs["audience"] = settings.clerk_jwt_audience
    if settings.clerk_jwt_issuer:
        decode_kwargs["issuer"] = settings.clerk_jwt_issuer

    if settings.clerk_jwt_key:
        payload = jwt.decode(token, settings.clerk_jwt_key, **decode_kwargs)
    else:
        if not settings.clerk_jwks_url:
            raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="CLERK_JWKS_URL is not configured")
        signing_key = _jwks_client(settings.clerk_jwks_url).get_signing_key_from_jwt(token)
        payload = jwt.decode(token, signing_key.key, **decode_kwargs)

    if settings.clerk_authorized_parties:
        authorized_party = payload.get("azp")
        if authorized_party not in settings.clerk_authorized_parties:
            raise InvalidTokenError("Token authorized party is not allowed")

    return payload


async def require_user(request: Request) -> AuthContext:
    cached_context = getattr(request.state, "auth", None)
    if isinstance(cached_context, AuthContext):
        return cached_context

    settings = get_settings()
    credentials = await bearer_scheme(request)
    token = _token_from_request(request, credentials)

    if not token:
        if not settings.auth_required:
            context = AuthContext(user_id="dev-anonymous", session_id=None, claims={"dev": True})
            request.state.auth = context
            return context
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication token is required")

    try:
        claims = _decode_clerk_token(token)
    except HTTPException:
        raise
    except (PyJWKClientConnectionError, URLError, TimeoutError) as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Identity provider unreachable") from exc
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication token is invalid") from exc

    user_id = str(claims.get("sub") or "").strip()
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication token is missing a user id")

    context = AuthContext(user_id=user_id, session_id=claims.get("sid"), claims=claims)
    request.state.auth = context
    return context
