"""Player microphone capture, mute, levels, and voice-activity detection."""
from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, cast

from . import transport
from .types import JsonObject, JsonValue, task

if TYPE_CHECKING:
    from .session import ClientSession

__all__ = ["Microphone", "MicrophoneState"]


@dataclass(frozen=True, slots=True)
class MicrophoneState:
    """The player's microphone as reported by their client.

    Attributes:
        running: A capture stream is open.
        muted: Captured audio is discarded while muted.
        stream_id: The open stream, or ``None`` when not running.
        sample_rate: Capture sample rate in Hz, or ``None`` when not running.
        channels: Capture channel count, or ``None`` when not running.
    """

    running: bool
    muted: bool
    stream_id: str | None
    sample_rate: int | None
    channels: int | None


def _int_or_none(value: object) -> int | None:
    return value if isinstance(value, int) and not isinstance(value, bool) else None


class Microphone:
    """Microphone control for one player. Access it as ``session.microphone``.

    Captured audio is sent to the server on the ``microphone_control`` and ``microphone``
    channels. Levels and voice-activity events arrive through ``client.events.on_data``
    on the ``microphone.level`` and ``microphone_vad`` channels.
    """

    __slots__ = ("_session",)

    def __init__(self, session: ClientSession) -> None:
        """Bind to ``session``. Constructed by :class:`ClientSession`."""
        self._session = session

    @task
    async def start(
        self,
        stream_id: str | None = None,
        *,
        sample_rate: int = 16000,
        channels: int = 1,
        chunk_size: int = 4096,
        timeout: float | None = None,
    ) -> str:
        """Open the player's microphone and start capturing.

        Returns:
            The stream id used to stop the capture and subscribe to levels.

        Raises:
            CapabilityError: With code ``MIC_START_FAILED`` when there is no input device or the stream already runs.
        """
        args: dict[str, object] = {"sample_rate": sample_rate, "channels": channels, "chunk_size": chunk_size}
        if stream_id is not None:
            args["stream_id"] = stream_id
        result = await transport.command(self._session.player, "microphone.start", cast("dict[str, JsonValue]", args), timeout=timeout)
        return str(result.get("stream_id", stream_id or ""))

    @task
    async def stop(self, stream_id: str, *, timeout: float | None = None) -> JsonObject:
        """Stop a capture stream."""
        return await transport.command(
            self._session.player, "microphone.stop", {"stream_id": stream_id}, timeout=timeout,
        )

    @task
    async def set_mute(self, muted: bool, *, timeout: float | None = None) -> JsonObject:
        """Mute or unmute the capture. Muted audio is not sent to the server."""
        return await transport.command(self._session.player, "microphone.set_mute", {"muted": muted}, timeout=timeout)

    @task
    async def state(self, *, timeout: float | None = None) -> MicrophoneState:
        """Report whether the microphone is capturing and muted."""
        result = await transport.command(self._session.player, "microphone.get_state", {}, timeout=timeout)
        stream_id = result.get("stream_id")
        return MicrophoneState(
            running=result.get("running") is True,
            muted=result.get("muted") is True,
            stream_id=str(stream_id) if stream_id is not None else None,
            sample_rate=_int_or_none(result.get("sample_rate")),
            channels=_int_or_none(result.get("channels")),
        )

    @task
    async def subscribe_levels(self, stream_id: str, *, interval: float = 0.25, timeout: float | None = None) -> JsonObject:
        """Send input level reports every ``interval`` seconds on the ``microphone.level`` channel."""
        return await transport.command(
            self._session.player,
            "microphone.level.subscribe",
            {"stream_id": stream_id, "interval_ms": round(interval * 1000)},
            timeout=timeout,
        )

    @task
    async def unsubscribe_levels(self, stream_id: str, *, timeout: float | None = None) -> JsonObject:
        """Stop level reports for a stream."""
        return await transport.command(
            self._session.player, "microphone.level.unsubscribe", {"stream_id": stream_id}, timeout=timeout,
        )

    @task
    async def configure_vad(
        self,
        enabled: bool,
        *,
        threshold: float = 0.02,
        min_speech: float = 0.2,
        timeout: float | None = None,
    ) -> JsonObject:
        """Enable voice-activity detection. Only speech above ``threshold`` for ``min_speech`` seconds is sent.

        Args:
            enabled: Turn detection on or off.
            threshold: RMS level in ``[0, 1]`` that counts as speech.
            min_speech: Seconds the level must stay above ``threshold`` before audio is sent.
            timeout: Seconds to wait for the client.
        """
        return await transport.command(
            self._session.player,
            "microphone.vad.set",
            {"enabled": enabled, "threshold": threshold, "min_speech_ms": round(min_speech * 1000)},
            timeout=timeout,
        )

