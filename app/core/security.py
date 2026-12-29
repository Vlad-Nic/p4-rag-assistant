"""Checks P3 login tokens (p3-t2-lms, docs/adr/0002-identity-token-contract.md).

Use in a route:
    principal: CurrentPrincipal          any logged-in user
    Depends(require_role("ADMIN"))       only that role

Never take the user, role or allowed courses from the request body.
"""

from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from typing import Annotated, Any

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import Settings, get_settings
from app.core.errors import ApiError


@dataclass(frozen=True)
class Principal:
    user_id: str
    roles: frozenset[str]


@lru_cache
def get_jwks_client(url: str) -> jwt.PyJWKClient:
    # Keeps the public keys for 5 minutes and refetches when it sees a new kid.
    return jwt.PyJWKClient(url, lifespan=300, timeout=5)


def signing_key(token: str, settings: Settings) -> Any:
    return get_jwks_client(settings.jwks_url).get_signing_key_from_jwt(token).key


def _unauthorized() -> ApiError:
    # The reason is not shown: it would help someone who is trying to forge a token.
    return ApiError(
        401, "UNAUTHORIZED", "Authentication required", headers={"WWW-Authenticate": "Bearer"}
    )


_bearer = HTTPBearer(auto_error=False)


def get_current_principal(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> Principal:
    if credentials is None:
        raise _unauthorized()
    token = credentials.credentials
    try:
        claims = jwt.decode(
            token,
            signing_key(token, settings),
            algorithms=["RS256"],
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience,
            options={"require": ["exp", "iat", "iss", "aud", "sub"]},
        )
    except jwt.PyJWKClientConnectionError as error:
        raise ApiError(503, "IDENTITY_UNAVAILABLE", "Cannot check logins right now") from error
    except jwt.PyJWTError as error:
        raise _unauthorized() from error

    roles = claims.get("roles")
    if claims.get("status") != "ACTIVE" or not isinstance(roles, list):
        raise _unauthorized()
    return Principal(user_id=claims["sub"], roles=frozenset(str(role) for role in roles))


CurrentPrincipal = Annotated[Principal, Depends(get_current_principal)]


def require_role(*allowed: str) -> Callable[[Principal], Principal]:
    def check(principal: CurrentPrincipal) -> Principal:
        if principal.roles.isdisjoint(allowed):
            raise ApiError(403, "FORBIDDEN", "You are not allowed to do this")
        return principal

    return check
