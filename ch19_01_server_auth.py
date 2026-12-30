"""Authentication and authorization for Agent Server."""
import uuid
import jwt
from langgraph_sdk import Auth
import loan_records as records
from ch17_01_settings import load_settings
from ch17_02_identity import read_token

auth = Auth()
settings = load_settings()
# Agent Server derives each default assistant ID from its graph ID
GRAPHS = uuid.UUID("6ba7b821-9dad-11d1-80b4-00c04fd430c8")
FOR_CUSTOMERS = {str(uuid.uuid5(GRAPHS, "policy_qa")), "policy_qa"}

@auth.authenticate
async def authenticate(authorization: str | None):
    scheme, _, token = (authorization or "").partition(" ")
    try:
        if scheme.lower() != "bearer":
            raise jwt.InvalidTokenError("no token")
        user = read_token(token, settings)
    except jwt.PyJWTError:
        raise Auth.exceptions.HTTPException(401, "Sign in again")
    return {"identity": user.id, "permissions": [user.role]}

def is_manager(ctx):
    return ("manager" in ctx.permissions
            and ctx.user.identity in records.MANAGERS)

@auth.on
async def deny_by_default(ctx, value):
    return is_manager(ctx)

@auth.on.assistants.read
async def read_assistants(ctx, value):
    return True

@auth.on.assistants.search
async def search_assistants(ctx, value):
    return True

@auth.on.threads
async def own_threads(ctx, value):
    """Every thread call is filtered to the caller's own."""
    if is_manager(ctx):
        return True
    owner = {"owner": ctx.user.identity}
    value.setdefault("metadata", {}).update(owner)
    return owner

@auth.on.threads.update
async def no_state_edits(ctx, value):
    return is_manager(ctx)      # a customer cannot rewrite state

@auth.on.threads.create_run
async def guard_runs(ctx, value):
    if is_manager(ctx):
        return True
    asked = value.get("kwargs") or {}
    # No resume or goto: that is how approvals are given
    if asked.get("command"):
        return False
    if str(value.get("assistant_id")) not in FOR_CUSTOMERS:
        return False
    value.setdefault("metadata", {})["owner"] = ctx.user.identity
    return {"owner": ctx.user.identity}

@auth.on.store
async def own_memory(ctx, value):
    namespace = tuple(value.get("namespace") or ())
    return (is_manager(ctx)
            or namespace[:1] == (ctx.user.identity,))
