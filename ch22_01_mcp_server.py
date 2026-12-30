"""The loan services, offered to any MCP client."""
from typing import Annotated, Literal
from pydantic import BaseModel
from mcp.server.mcpserver import Elicit, MCPServer, Resolve
from mcp.server.mcpserver.exceptions import ToolError
import loan_records as records
from ch17_02_identity import may_view
from ch19_02_guard import TooMany
from ch20_04_document_guard import quarantine

class Confirm(BaseModel):
    confirm: bool

def ask_confirm(application_id: str):
    """Runs before submit_request: the server asks a person."""
    return Elicit(f"Send a request for {application_id}?", Confirm)

def build_server(whoami, retriever, shared, **options):
    """whoami() returns the signed-in User, never a tool input."""
    server = MCPServer("loan-services", version="1.0.0", **options)
    retriever, _ = quarantine(retriever)    # Chapter 20

    def limit():
        try:
            shared.limiter.spend(whoami().id)
        except TooMany as wait:
            raise ToolError(f"Too many requests. Try again in "
                            f"{wait.seconds} seconds")

    def check(application_id):
        limit()
        if not may_view(whoami(), application_id):
            # ToolError text reaches the client; other errors
            # are hidden, so they cannot leak internal details
            raise ToolError("No such application")

    @server.tool()
    def application_status(application_id: str) -> str:
        """Current status of one loan application."""
        check(application_id)
        state, note = records.get_status(application_id)
        if state == "REFERRED" and whoami().role == "customer":
            note = "A loan officer will contact you."
        return f"{state}. {note}"

    @server.tool()
    def search_policy(query: str,
                      product: Literal["home", "car"]) -> str:
        """Search the bank's loan policy."""
        limit()
        found = retriever.hybrid(query[:500], product, k=3)
        return "\n".join(
            f"[{d.metadata['id']}] {d.page_content}" for d in found)

    @server.tool()
    def submit_request(
            application_id: str, message: str,
            answer: Annotated[Confirm, Resolve(ask_confirm)]) -> str:
        """Ask the bank to review an application."""
        check(application_id)
        if not answer.confirm:
            return "Not sent."
        shared.audit.add(whoami().id, "mcp.submit_request",
                         application_id, "")     # written first
        shared.save_request(application_id, message[:500])
        return "Received. It is waiting for review."

    @server.resource("policy://{product}")
    def policy_text(product: str) -> str:
        """All policy passages for one product."""
        chunks = retriever.chunks.values()
        return "\n".join(c.page_content for c in chunks
                         if c.metadata["product"] == product)

    @server.prompt()
    def explain_charge(product: str) -> str:
        """A ready-made question a person can pick."""
        return f"Explain the charges on a {product} loan."

    return server
