"""Voice playback: a player hears another player's microphone.

Transport: the speaker's client sends mic chunks to the server on the
``microphone_chunk`` channel. The server relays each chunk to every listener as an
``audio_stream_chunk``, which the listener's client plays on the stream
``voice:<speaker>`` opened by :meth:`Voice.listen`.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from . import transport
from .events import Event, EventHub
from .types import JsonObject, task

if TYPE_CHECKING:
    from .session import ClientSession

__all__ = ["Voice"]

MIC_CHANNEL = "microphone_chunk"


def _stream_id(speaker: str) -> str:
    return f"voice:{speaker}"


class _VoiceRelay:
    """Server-side routing from speakers to listeners. One instance per process."""

    def __init__(self) -> None:
        self._listeners: dict[str, dict[str, ClientSession]] = {}
        self._hooked = False

    def add(self, speaker: str, listener: ClientSession) -> None:
        if not self._hooked:
            EventHub().on_data(self._on_data)
            self._hooked = True
        self._listeners.setdefault(speaker, {})[_name(listener)] = listener

    def remove(self, speaker: str, listener: ClientSession) -> None:
        routes = self._listeners.get(speaker)
        if routes is None:
            return
        routes.pop(_name(listener), None)
        if not routes:
            del self._listeners[speaker]

    def listeners(self, speaker: str) -> list[ClientSession]:
        return list(self._listeners.get(speaker, {}).values())

    def _on_data(self, event: Event[JsonObject]) -> object:
        if event.channel != MIC_CHANNEL or event.sender is None:
            return None
        chunk = event.data.get("data_b64")
        if not isinstance(chunk, str):
            return None
        for listener in self.listeners(event.sender):
            listener.send_data("audio_stream_chunk", {"stream_id": _stream_id(event.sender), "data_b64": chunk})
        return None


def _name(session: ClientSession) -> str:
    return str(getattr(session.player, "name", id(session.player)))


_RELAY = _VoiceRelay()


class Voice:
    """Listen to other players' microphones. Access it as ``session.voice``.

    Speakers start capture with ``session.microphone.start()``. Listeners call
    :meth:`listen` with the speaker's name.
    """

    __slots__ = ("_session",)

    def __init__(self, session: ClientSession) -> None:
        """Bind to ``session``. Constructed by :class:`ClientSession`."""
        self._session = session

    @task
    async def listen(
        self,
        speaker: str,
        *,
        sample_rate: int = 16000,
        channels: int = 1,
        timeout: float | None = None,
    ) -> str:
        """Start playing ``speaker``'s microphone on this player's client.

        Args:
            speaker: The speaking player's name.
            sample_rate: Must match the speaker's capture rate. The default matches ``microphone.start``.
            channels: Must match the speaker's capture channel count.
            timeout: Seconds to wait for the client.

        Returns:
            The local stream id the audio plays on, ``voice:<speaker>``.
        """
        _RELAY.add(speaker, self._session)
        try:
            await transport.command(
                self._session.player,
                "voice.subscribe",
                {"source_player": speaker, "sample_rate": sample_rate, "channels": channels},
                timeout=timeout,
            )
        except Exception:
            _RELAY.remove(speaker, self._session)
            raise
        return _stream_id(speaker)

    @task
    async def stop_listening(self, speaker: str, *, timeout: float | None = None) -> JsonObject:
        """Stop playing ``speaker``'s microphone on this player's client."""
        _RELAY.remove(speaker, self._session)
        return await transport.command(
            self._session.player, "voice.unsubscribe", {"source_player": speaker}, timeout=timeout,
        )
