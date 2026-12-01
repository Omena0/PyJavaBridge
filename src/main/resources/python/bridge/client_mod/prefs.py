"""Client preferences stored by the client mod for a player."""
from __future__ import annotations

from typing import TYPE_CHECKING

from . import transport
from .types import JsonValue, task

if TYPE_CHECKING:
    from .session import ClientSession

__all__ = ["Prefs"]


class Prefs:
    """Key/value preferences kept on the player's client. Access it as ``session.prefs``.

    Values must be JSON-compatible. Keys are strings.
    """

    __slots__ = ("_session",)

    def __init__(self, session: ClientSession) -> None:
        """Bind to ``session``. Constructed by :class:`ClientSession`."""
        self._session = session

    @task
    async def get(self, key: str, *, timeout: float | None = None) -> JsonValue:
        """Return the stored value for ``key``, or ``None`` when unset."""
        result = await transport.command(self._session.player, "client.pref.get", {"key": key}, timeout=timeout)
        return result.get("value")

    @task
    async def set(self, key: str, value: JsonValue, *, timeout: float | None = None) -> None:
        """Store ``value`` under ``key``. Setting ``None`` removes the key."""
        await transport.command(
            self._session.player, "client.pref.set", {"key": key, "value": value}, timeout=timeout,
        )
