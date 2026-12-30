"""Serve MCP over HTTP, with a checked token on every request."""
import os
from dataclasses import replace
import jwt
from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from mcp.server.transport_security import TransportSecuritySettings
from ch12_04_persistent import open_index
from ch17_01_settings import load_settings
from ch17_02_identity import User, read_token
from ch22_01_mcp_server import build_server
from ch22_05_shared import connect

URL = os.getenv("MCP_URL", "http://127.0.0.1:8800/mcp")

class BankTokens:
    """Accept only tokens issued for this server."""
    def __init__(self, settings, url):
        self.url = url
        audience = os.getenv("MCP_AUDIENCE", "loan-mcp")
        self.settings = replace(settings, jwt_audience=audience)

    async def verify_token(self, token):
        try:
            user = read_token(token, self.settings)
        except jwt.PyJWTError:
            return None                        # answered with 401
        return AccessToken(token=token, client_id=user.id,
                           scopes=[user.role], resource=self.url)

def signed_in():
    token = get_access_token()
    return User(token.client_id, token.scopes[0])

def build_http_server(settings, retriever, url=URL, shared=None):
    issuer = os.getenv("OAUTH_ISSUER", "http://127.0.0.1:9000")
    return build_server(
        signed_in, retriever, shared or connect(settings),
        token_verifier=BankTokens(settings, url),
        auth=AuthSettings(
            issuer_url=issuer, resource_server_url=url,
            validate_token_resource=True))

def app():
    """uvicorn ch22_02_mcp_http:app --factory --port 8800"""
    server = build_http_server(load_settings(), open_index()[0])
    hosts = os.getenv("MCP_ALLOWED_HOSTS",
                      "127.0.0.1:*,localhost:*")
    # other Host headers get 421 (blocks DNS rebinding)
    return server.streamable_http_app(
        transport_security=TransportSecuritySettings(
            allowed_hosts=hosts.split(",")))
