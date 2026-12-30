"""All service settings in one place, checked before start-up."""
import os
from dataclasses import dataclass

@dataclass(frozen=True)
class Settings:
    environment: str
    jwt_secret: str
    jwt_issuer: str
    jwt_audience: str
    jwks_url: str
    database_url: str
    tracing: bool
    project: str
    rate_per_minute: int

def load_settings(env=None):
    env = os.environ if env is None else env
    settings = Settings(
        environment=env.get("APP_ENV", "development"),
        jwt_secret=env.get("JWT_SECRET", ""),
        jwt_issuer=env.get("JWT_ISSUER", "loan-bank"),
        jwt_audience=env.get("JWT_AUDIENCE", "loan-api"),
        jwks_url=env.get("JWKS_URL", ""),
        database_url=env.get("DATABASE_URL", ""),
        tracing=env.get("LANGSMITH_TRACING", "").lower() == "true",
        project=env.get("LANGSMITH_PROJECT", "loan-assistant-dev"),
        rate_per_minute=int(env.get("RATE_PER_MINUTE", "30")))
    problems = check(settings, env)
    if problems:  # fail at start, not on the first request
        raise RuntimeError("; ".join(problems))
    return settings

def check(settings, env):
    problems = []
    if not settings.jwks_url and len(settings.jwt_secret) < 32:
        problems.append("set JWKS_URL or a 32+ character JWT_SECRET")
    if settings.environment == "production":
        if not settings.database_url:
            problems.append("production needs DATABASE_URL")
        if len(env.get("LANGGRAPH_AES_KEY", "")) not in (16, 24, 32):
            problems.append("production needs LANGGRAPH_AES_KEY")
    return problems
