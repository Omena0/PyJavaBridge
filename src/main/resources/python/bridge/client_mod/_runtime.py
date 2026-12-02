"""Runtime wiring for the client-mod package.

``bridge.__init__`` assigns the live connection here when a script starts. Every
other module in this package reads it through :func:`connection`, so there is a
single injection point.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from bridge.connection import BridgeConnection

_connection: BridgeConnection | None = None


def connection() -> BridgeConnection:
    """Return the live bridge connection.

    Raises:
        RuntimeError: If called before the script runtime has started.
    """
    if _connection is None:
        raise RuntimeError("client_mod is not initialised: no bridge connection is available")
    return _connection
