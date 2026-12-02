"""Server-to-client audio streaming for one player."""
from __future__ import annotations

import asyncio
import base64
import shutil
from collections.abc import AsyncIterable, Callable, Iterable
from typing import TYPE_CHECKING, TypeAlias, Union

from . import transport
from .errors import CapabilityError
from .types import JsonObject, JsonValue, task

if TYPE_CHECKING:
    from .session import ClientSession

__all__ = ["Audio", "AudioSource"]

AudioSource: TypeAlias = Union[
    AsyncIterable[bytes],
    Iterable[bytes],
    Callable[[], Union[AsyncIterable[bytes], Iterable[bytes]]],
]
"""PCM byte chunks from an async iterable, a sync iterable, or a callable returning either."""

_CHUNK_TIMEOUT = 10.0
_JOIN_TIMEOUT = 2.0
_DEFAULT_FORMAT = {"sample_rate": 48000, "channels": 2}


def _has_msgpack() -> bool:
    try:
        import msgpack  # type: ignore[import-not-found]  # noqa: F401
    except ImportError:
        return False
    return True


class Audio:
    """Stream audio to a player's client. Access it as ``session.audio``.

    Streams are identified by a ``stream_id``. Pass the id returned by :meth:`play_file`
    or :meth:`play_generator` to :meth:`pause`, :meth:`resume`, :meth:`set_volume`, or :meth:`stop`.
    """

    __slots__ = ("_session", "_msgpack")

    def __init__(self, session: ClientSession) -> None:
        """Bind to ``session``. Constructed by :class:`ClientSession`."""
        self._session = session
        self._msgpack = _has_msgpack()

    async def _send_chunk(self, stream_id: str, chunk: bytes) -> None:
        if self._msgpack:
            payload: dict[str, object] = {"stream_id": stream_id, "data": chunk}
        else:
            payload = {"stream_id": stream_id, "data_b64": base64.b64encode(chunk).decode("ascii")}
        await transport.send_data(self._session.player, "audio_stream_chunk", payload)

    async def _start(self, stream_id: str | None, sample_rate: int, channels: int) -> str:
        args: dict[str, JsonValue] = {"sample_rate": sample_rate, "channels": channels}
        if stream_id is not None:
            args["stream_id"] = stream_id
        started = await transport.command(self._session.player, "audio.stream.start", args)
        sid = started.get("stream_id")
        return str(sid) if sid is not None else (stream_id or "")

    async def _stop(self, stream_id: str) -> None:
        await transport.command(self._session.player, "audio.stream.stop", {"stream_id": stream_id})

    @task
    async def play_file(
        self,
        path: str,
        *,
        stream_id: str | None = None,
        sample_rate: int = 48000,
        channels: int = 2,
        chunk_size: int = 4096,
        stop_when_done: bool = True,
    ) -> str:
        """Decode an audio file with ``ffmpeg`` and stream it until it ends.

        WAV files are decoded by ffmpeg too. The server must have ``ffmpeg`` on its PATH
        unless the file is WAV.

        Returns:
            The stream id, after the whole file has been sent.

        Raises:
            CapabilityError: With code ``NO_FFMPEG`` or ``FFMPEG_START_FAILED`` when decoding cannot start.
        """
        if shutil.which("ffmpeg") is None and not path.lower().endswith(".wav"):
            raise CapabilityError("audio.file", "NO_FFMPEG", "ffmpeg is not available to decode the file")
        sid = await self._start(stream_id, sample_rate, channels)
        try:
            cmd = ["ffmpeg", "-i", path, "-f", "s16le", "-acodec", "pcm_s16le",
                   "-ac", str(channels), "-ar", str(sample_rate), "-hide_banner", "-loglevel", "error", "-"]
            proc = await asyncio.create_subprocess_exec(
                *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
            )
            if proc.stdout is None:
                proc.kill()
                await proc.wait()
                raise CapabilityError("audio.file", "FFMPEG_START_FAILED", "ffmpeg did not expose stdout")
            while True:
                chunk = await proc.stdout.read(chunk_size)
                if not chunk:
                    break
                await self._send_chunk(sid, chunk)
            await proc.wait()
            return sid
        finally:
            if stop_when_done:
                await self._stop(sid)

    @task
    async def play_generator(
        self,
        source: AudioSource,
        *,
        stream_id: str | None = None,
        sample_rate: int = 48000,
        channels: int = 2,
        chunk_size: int = 4096,
        stop_when_done: bool = True,
    ) -> str:
        """Stream PCM bytes produced by ``source``.

        Sync iterables are pulled on a worker thread so they never block the event loop.
        Empty chunks are skipped.

        Returns:
            The stream id, after the source is exhausted.

        Raises:
            TimeoutError: If the source stalls for more than 10 seconds.
            RuntimeError: If a sync source raises. The original error is chained.
        """
        del chunk_size  # The source controls chunk boundaries.
        sid = await self._start(stream_id, sample_rate, channels)
        try:
            produced = source() if callable(source) else source
            if isinstance(produced, AsyncIterable):
                async for chunk in produced:
                    if chunk:
                        await self._send_chunk(sid, chunk)
            else:
                await self._pump_sync(sid, produced)
            return sid
        finally:
            if stop_when_done:
                await self._stop(sid)

    async def _pump_sync(self, sid: str, produced: Iterable[bytes]) -> None:
        loop = asyncio.get_running_loop()
        sentinel = object()
        queue: asyncio.Queue[object] = asyncio.Queue(maxsize=16)
        errors: list[BaseException] = []

        def producer() -> None:
            try:
                for chunk in produced:
                    if chunk:
                        asyncio.run_coroutine_threadsafe(queue.put(chunk), loop).result(timeout=_CHUNK_TIMEOUT)
            except Exception as exc:
                errors.append(exc)
            finally:
                try:
                    asyncio.run_coroutine_threadsafe(queue.put(sentinel), loop).result(timeout=_JOIN_TIMEOUT)
                except Exception:
                    pass

        worker = loop.run_in_executor(None, producer)
        try:
            while True:
                item = await asyncio.wait_for(queue.get(), timeout=_CHUNK_TIMEOUT)
                if item is sentinel:
                    break
                if isinstance(item, (bytes, bytearray)):
                    await self._send_chunk(sid, bytes(item))
        finally:
            await asyncio.wait_for(worker, timeout=_JOIN_TIMEOUT)
        if errors:
            raise RuntimeError("audio source raised an error") from errors[0]

    @task
    async def stop(self, stream_id: str) -> JsonObject:
        """Stop a stream. Safe to call for a stream that already finished."""
        return await transport.command(self._session.player, "audio.stream.stop", {"stream_id": stream_id})

    @task
    async def pause(self, stream_id: str) -> JsonObject:
        """Pause a stream. Resume it with :meth:`resume`."""
        return await transport.command(self._session.player, "audio.stream.pause", {"stream_id": stream_id})

    @task
    async def resume(self, stream_id: str) -> JsonObject:
        """Resume a paused stream."""
        return await transport.command(self._session.player, "audio.stream.resume", {"stream_id": stream_id})

    @task
    async def set_volume(self, stream_id: str, volume: float) -> JsonObject:
        """Set a stream's volume. ``1.0`` is the stream's original level."""
        return await transport.command(
            self._session.player, "audio.stream.set_volume", {"stream_id": stream_id, "volume": volume},
        )

