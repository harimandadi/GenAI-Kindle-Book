"""Who is calling, and what may they see?"""
import re
import time
from dataclasses import dataclass
import jwt
import loan_records as records

ROLES = {"customer", "manager"}
USER_ID = re.compile(r"[A-Za-z0-9_-]{1,40}")

@dataclass(frozen=True)
class User:
    id: str
    role: str

def read_token(token, settings):
    """Return the User, or raise jwt.InvalidTokenError."""
    if settings.jwks_url:   # production: your identity provider
        keys = jwt.PyJWKClient(settings.jwks_url)
        key = keys.get_signing_key_from_jwt(token).key
        algorithm = "RS256"
    else:                   # development: a shared secret
        key, algorithm = settings.jwt_secret, "HS256"
    claims = jwt.decode(
        token, key, algorithms=[algorithm],
        issuer=settings.jwt_issuer, audience=settings.jwt_audience,
        options={"require": ["exp", "sub", "iss", "aud"]})
    role = claims.get("role")
    if role not in ROLES or not USER_ID.fullmatch(claims["sub"]):
        raise jwt.InvalidTokenError("unknown user or role")
    return User(claims["sub"], role)

def make_token(user_id, role, settings, minutes=15):
    """For development and tests. Production tokens come from
    your identity provider."""
    now = int(time.time())
    return jwt.encode(
        {"sub": user_id, "role": role, "iat": now,
         "exp": now + minutes * 60, "iss": settings.jwt_issuer,
         "aud": settings.jwt_audience},
        settings.jwt_secret, algorithm="HS256")

def may_view(user, application_id):
    return (user.role == "manager"
            or records.owns(user.id, application_id))

def may_decide(user):
    return user.role == "manager" and user.id in records.MANAGERS
