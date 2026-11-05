"""Legacy MCP contracts — retained for import compatibility.

These vendor-neutral ABCs (``MCPTransport``, ``MCPServer``, ``MCPClient``)
were ERIE's original MCP surface. They are **deprecated legacy contracts**:
they no longer describe ERIE's active MCP runtime, and no runtime code
implements or consumes them.

ERIE's active MCP runtime is built on the official MCP SDK and is exposed
through :mod:`erie.mcp` (``create_mcp_server``, ``run_stdio_server``,
``create_http_app``, ``run_http_server``). The SDK owns transport and wire
semantics. The historical model of these contracts — a consumer-supplied
``MCPTransport`` opened and closed by the engine, ``MCPServer.serve(transport)``
as the serving path, and a matching ``MCPClient.connect(transport)`` — does
not model that runtime.

These ABCs are preserved so existing imports keep resolving. They are
eligible for removal in a future breaking release. New integrations must use
:mod:`erie.mcp`. They are deliberately dependency-free: importing this
module never requires the optional MCP SDK.
"""

from __future__ import annotations

from abc import ABC, abstractmethod


class MCPTransport(ABC):
    """Legacy contract for an MCP transport connection.

    Deprecated: retained only so existing imports keep resolving. ERIE's
    runtime does not own transport objects — the official MCP SDK (through
    :mod:`erie.mcp`) provides transports. Eligible for removal in a future
    breaking release.
    """

    @abstractmethod
    def open(self) -> None:
        """Open the transport connection."""

    @abstractmethod
    def close(self) -> None:
        """Close the transport connection."""


class MCPServer(ABC):
    """Legacy contract for an MCP server exposing the engine's public contracts.

    Deprecated: retained only so existing imports keep resolving.
    ``serve(transport)`` is not ERIE's serving path — the active runtime
    composes the official SDK's server (``erie.mcp.create_mcp_server``) and
    serves it over stdio or Streamable HTTP. Eligible for removal in a
    future breaking release.
    """

    @abstractmethod
    def serve(self, transport: MCPTransport) -> None:
        """Serve the engine over a transport connection."""


class MCPClient(ABC):
    """Legacy contract for an MCP client consuming a server.

    Deprecated: retained only so existing imports keep resolving. ERIE
    ships no client; consumers connect with any MCP client against the
    runtime served through :mod:`erie.mcp`. Eligible for removal in a
    future breaking release.
    """

    @abstractmethod
    def connect(self, transport: MCPTransport) -> None:
        """Connect to a server over a transport connection."""
