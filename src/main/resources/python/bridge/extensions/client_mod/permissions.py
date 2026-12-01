"""Client permissions for one player."""
from __future__ import annotations

from collections.abc import Iterable
from typing import TYPE_CHECKING

from . import transport
from .types import JsonObject, task

if TYPE_CHECKING:
    from .session import ClientSession

__all__ = ["Permissions"]


class Permissions:
    """Permission requests for a player's client-mod session.

    Access it as ``session.permissions``.
    """

    __slots__ = ("_session",)

    def __init__(self, session: ClientSession) -> None:
        """Bind to ``session``. Constructed by :class:`ClientSession`."""
        self._session = session

    @task
    async def request(
        self,
        capabilities: Iterable[str],
        *,
        reason: str | None = None,
        remember: bool = True,
        timeout: float | None = None,
    ) -> JsonObject:
        """Ask the player to grant capabilities. Opens the consent prompt on their client.

        Args:
            capabilities: Capability names to request.
            reason: Text shown in the prompt explaining why the permission is needed.
            remember: Whether the grant persists across sessions when the player accepts.
            timeout: Seconds to wait for the player to answer. Defaults to ``client.defaults.prompt_timeout``.

        Returns:
            The client's answer, including whether the prompt was accepted.
        """
        return await transport.set_permissions(self._session.player, capabilities, reason, remember, timeout)

    @task
    async def current(self) -> list[str]:
        """Capabilities the player has granted to this session."""
        return await transport.get_permissions(self._session.player)

    @task
    async def is_granted(self, capability: str) -> bool:
        """Whether ``capability`` is currently granted."""
        return await transport.is_granted(self._session.player, capability)
