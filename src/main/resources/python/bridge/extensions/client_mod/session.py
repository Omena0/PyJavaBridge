"""The per-player client-mod handle."""
from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING

from . import transport
from .errors import ClientModError
from .types import Err, JsonObject, JsonValue, Ok, Result, task
from .permissions import Permissions
from .audio import Audio
from .world import World
from .ui import Ui
from .prefs import Prefs
from .microphone import Microphone
from .voice import Voice

if TYPE_CHECKING:
    from bridge.wrappers import Player

__all__ = ["ClientSession"]


class ClientSession:
    """Client-mod features for one player.

    Create one with ``client.session(player)``. Feature areas hang off the session as
    namespaces: ``permissions``, ``audio``, ``world``, ``ui``, ``prefs``, ``microphone``, ``voice``.

    Every method that talks to the client returns a :class:`~bridge.extensions.client_mod.types.ClientTask`.
    Await it for the result, or call it without awaiting to fire and forget.
    """

    __slots__ = ("_player", "permissions", "audio", "world", "ui", "prefs", "microphone", "voice")

    def __init__(self, player: Player) -> None:
        """Create a handle for ``player``. Prefer ``client.session(player)``."""
        self._player = player
        self.permissions = Permissions(self)
        self.audio = Audio(self)
        self.world = World(self)
        self.ui = Ui(self)
        self.prefs = Prefs(self)
        self.microphone = Microphone(self)
        self.voice = Voice(self)

    @property
    def player(self) -> Player:
        """The player this handle is bound to."""
        return self._player

    @task
    async def is_available(self) -> bool:
        """Whether the player has a bound client-mod session right now.

        Use this to decide whether to offer client features at all. Requests made while
        unavailable raise :class:`~bridge.extensions.client_mod.SessionUnavailableError`.
        """
        return await transport.is_available(self._player)

    @task
    async def call(
        self,
        capability: str,
        args: Mapping[str, JsonValue] | None = None,
        *,
        handle: str | None = None,
        timeout: float | None = None,
    ) -> JsonObject:
        """Invoke any registered client capability by name.

        This is the escape hatch for capabilities without a typed method. Failures raise.

        Args:
            capability: Capability name such as ``"raycast.cast"``.
            args: JSON arguments for the capability.
            handle: Optional handle the capability operates on.
            timeout: Seconds to wait for the client. Defaults to ``client.defaults.timeout``.

        Raises:
            PermissionDeniedError: The player has not granted the capability.
            CapabilityError: The client reported a failure.
            ClientTimeoutError: The client did not answer in time.
        """
        return await transport.command(self._player, capability, args, handle=handle, timeout=timeout)

    @task
    async def try_call(
        self,
        capability: str,
        args: Mapping[str, JsonValue] | None = None,
        *,
        handle: str | None = None,
        timeout: float | None = None,
    ) -> Result[JsonObject]:
        """Like :meth:`call`, but returns :class:`Ok` or :class:`Err` instead of raising."""
        try:
            return Ok(await transport.command(self._player, capability, args, handle=handle, timeout=timeout))
        except ClientModError as exc:
            return Err(exc)

    @task
    async def send_data(
        self,
        channel: str,
        payload: Mapping[str, JsonValue] | None = None,
        *,
        timeout: float | None = None,
    ) -> JsonObject:
        """Send a custom data message to the player's client mod.

        Client mods answer on the same channel; listen with ``client.events.on_data``.
        """
        return await transport.send_data(self._player, channel, payload, timeout=timeout)

    @task
    async def sync_scripts(self) -> bool:
        """Send the current client script manifest to this player.

        Scripts registered with ``client.scripts.register`` are sent on join automatically.
        Call this after registering a script while the player is online.
        """
        return await transport.sync_scripts(self._player)

    def __repr__(self) -> str:
        """Show the player name."""
        name = getattr(self._player, "name", None)
        return f"ClientSession(player={name if name is not None else self._player!r})"
