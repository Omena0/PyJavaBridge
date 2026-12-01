"""The client-mod entry point: ``client``.

Typical use::

    from bridge.extensions.client_mod import client

    session = client.session(player)
    if await session.is_available():
        await session.sync_scripts()
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from .config import DEFAULTS, Defaults
from .events import EventHub, subscribed_events
from .registry import RequestDataRegistry, ResourceRegistry, ScriptRegistry, StatusRegistry
from .session import ClientSession

if TYPE_CHECKING:
    from bridge.wrappers import Player

__all__ = ["ClientMod", "ClientInfo", "client"]


@dataclass(frozen=True, slots=True)
class ClientInfo:
    """A snapshot of client-mod settings for diagnostics. Returned by :meth:`ClientMod.describe`.

    Attributes:
        debug: Whether request logging is on.
        timeout: Default request timeout in seconds.
        prompt_timeout: Default prompt timeout in seconds.
        subscriptions: Bridge events this script is subscribed to.
    """

    debug: bool
    timeout: float
    prompt_timeout: float
    subscriptions: frozenset[str]


class ClientMod:
    """Server-side entry point for the client mod.

    Attributes:
        defaults: Process-wide timeouts and the debug switch. See :class:`Defaults`.
        status: Server-list status registration.
        scripts: Client scripts delivered on join.
        resources: Files clients can fetch.
        request_data: Values clients can read through the request-data channel.
        events: Decorator-style handlers for client data and permission changes.
    """

    def __init__(self) -> None:
        """Create the singleton. Use the module-level :data:`client` instead."""
        self.defaults: Defaults = DEFAULTS
        self.status: StatusRegistry = StatusRegistry()
        self.scripts: ScriptRegistry = ScriptRegistry()
        self.resources: ResourceRegistry = ResourceRegistry()
        self.request_data: RequestDataRegistry = RequestDataRegistry()
        self.events: EventHub = EventHub()

    def session(self, player: Player) -> ClientSession:
        """Return the client-mod handle for ``player``.

        The handle is cheap to create. Create one per call site or keep it for the player's session.
        """
        return ClientSession(player)

    def describe(self) -> ClientInfo:
        """Return a snapshot of the current settings and subscriptions."""
        return ClientInfo(
            debug=self.defaults.debug,
            timeout=self.defaults.timeout,
            prompt_timeout=self.defaults.prompt_timeout,
            subscriptions=subscribed_events(),
        )

    def __repr__(self) -> str:
        """Show the debug switch."""
        return f"ClientMod(debug={self.defaults.debug})"


client: ClientMod = ClientMod()
"""The process-wide client-mod entry point."""
