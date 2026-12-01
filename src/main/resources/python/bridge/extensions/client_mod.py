"""Client mod extension — high-level client capability bridge. [ext]"""
from __future__ import annotations

from collections.abc import Sequence

import asyncio as _asyncio
from dataclasses import dataclass
import base64 as _base64
import shutil as _shutil
import sys as _sys
from types import SimpleNamespace as _SimpleNamespace
from typing import Any as _Any, AsyncIterable as _AsyncIterable, Callable as _Callable, Iterable as _Iterable, cast as _cast

from bridge.connection import BridgeConnection as _BridgeConnection
from bridge.types import BridgeCall as _BridgeCall, async_task as _async_task

_connection: _BridgeConnection = None  # type: ignore[assignment]

_client_data_subscribed = False
_client_permission_subscribed = False
_client_status_subscribed = False

def _ensure_data_subscription() -> None:
    """Ensure data subscription."""
    global _client_data_subscribed
    if _client_data_subscribed or _connection is None:
        return
    _connection.subscribe("client_mod_data", False)
    _client_data_subscribed = True

def _ensure_permission_subscription() -> None:
    """Ensure permission subscription."""
    global _client_permission_subscribed
    if _client_permission_subscribed or _connection is None:
        return
    _connection.subscribe("client_mod_permission", False)
    _client_permission_subscribed = True


def _ensure_status_subscription() -> None:
    """Ensure status-request subscription."""
    global _client_status_subscribed
    if _client_status_subscribed or _connection is None:
        return
    _connection.subscribe("client_mod_status_request", False)
    _client_status_subscribed = True

def _has_msgpack() -> bool:
    """Has msgpack."""
    try:
        import msgpack  # type: ignore[import-not-found]
        return True
    except Exception:
        return False


class CapabilityError(RuntimeError):
    """Raised when a client capability call fails.

    Attributes:
        capability: Capability name that failed.
        code: Machine-readable failure code (for example ``PERMISSION_DENIED``).
        detail: Result payload returned by the client/plugin.
    """

    def __init__(self, capability: str, code: str, message: str, detail: dict[str, _Any] | None = None) -> None:
        super().__init__(f"{capability}: {message}")
        self.capability = capability
        self.code = code
        self.message = message
        self.detail = detail or {}

    def __repr__(self) -> str:
        return f"CapabilityError(capability={self.capability!r}, code={self.code!r})"


@dataclass
class RichGradient:
    """Per-character RGB gradient."""
    start: str | int
    end: str | int
    angle: float = 0.0

    def to_dict(self) -> dict[str, _Any]:
        return {"from": self.start, "to": self.end, "angle": self.angle}


@dataclass
class RichSpan:
    """A run of text with optional style changes."""
    text: str
    color: str | int | None = None
    gradient: RichGradient | None = None
    bold: bool = False
    italic: bool = False
    underlined: bool = False
    strikethrough: bool = False
    obfuscated: bool = False

    def to_dict(self) -> dict[str, _Any]:
        out: dict[str, _Any] = {"text": self.text}
        if self.color is not None:
            out["color"] = self.color
        if self.gradient is not None:
            out["gradient"] = self.gradient.to_dict()
        formats = {
            "bold": self.bold,
            "italic": self.italic,
            "underlined": self.underlined,
            "strikethrough": self.strikethrough,
            "obfuscated": self.obfuscated,
        }
        if any(formats.values()):
            out["format"] = formats
        return out


@dataclass
class RichLine:
    """One MOTD line. Spans are expanded per character by the client."""
    spans: list[RichSpan] | None = None
    text: str | None = None
    color: str | int | None = None
    gradient: RichGradient | None = None

    def to_dict(self) -> dict[str, _Any]:
        out: dict[str, _Any] = {}
        if self.spans is not None:
            out["runs"] = [span.to_dict() for span in self.spans]
        else:
            out["text"] = self.text or ""
        if self.color is not None:
            out["color"] = self.color
        if self.gradient is not None:
            out["gradient"] = self.gradient.to_dict()
        return out


MAX_MOTD_LINES = 2


@dataclass
class RichMotdText:
    """High-level MOTD used by the custom status response.

    ``background`` is a base64 PNG rendered behind the whole server-list item
    where supported by the client entry renderer.
    """
    lines: Sequence[RichLine | str]
    background: str | None = None

    def __post_init__(self) -> None:
        if len(self.lines) > MAX_MOTD_LINES:
            raise ValueError(f"RichMotdText supports at most {MAX_MOTD_LINES} lines, got {len(self.lines)}")

    def to_dict(self) -> dict[str, _Any]:
        lines = [line.to_dict() if isinstance(line, RichLine) else {"text": str(line)} for line in self.lines]
        out: dict[str, _Any] = {"lines": lines}
        if self.background is not None:
            out["background"] = self.background
        return out


@dataclass
class StatusResponse:
    """Custom server-list status fields returned by on_status_request."""
    motd: RichMotdText | str | None = None
    favicon: str | None = None
    server_name: str | None = None
    online_players: int | None = None
    max_players: int | None = None
    features: list[str] | None = None
    extra: dict[str, _Any] | None = None

    def to_dict(self) -> dict[str, _Any]:
        motd = self.motd.to_dict() if isinstance(self.motd, RichMotdText) else (
            {"lines": [{"text": self.motd}]} if isinstance(self.motd, str) else None)
        out = {key: value for key, value in {
            "motd": motd,
            "favicon": self.favicon,
            "server_name": self.server_name,
            "online_players": self.online_players,
            "max_players": self.max_players,
            "features": self.features,
        }.items() if value is not None}
        if self.extra:
            out.update(self.extra)
        return out


class ClientEvent:
    """Payload delivered to ``on_client_data`` handlers."""

    __slots__ = ("channel", "data", "raw")

    def __init__(self, channel: str | None, data: _Any, raw: _Any) -> None:
        self.channel = channel
        self.data = data
        self.raw = raw

    def __repr__(self) -> str:
        return f"ClientEvent(channel={self.channel!r})"


def _validate_text(name: str, value: object, *, allow_empty: bool = False) -> str:
    if not isinstance(value, str):
        raise TypeError(f"{name} must be a string")
    text_value = value.strip()
    if not text_value and not allow_empty:
        raise ValueError(f"{name} must be a non-empty string")
    return text_value


def _validate_timeout(timeout_ms: object) -> int:
    if not isinstance(timeout_ms, int) or isinstance(timeout_ms, bool) or timeout_ms <= 0:
        raise ValueError("timeout_ms must be a positive integer")
    return timeout_ms


_FAILURE_STATUSES = frozenset({"fail", "failed", "error", "denied", "timeout"})


def _failure(result: _Any) -> tuple[str, str, dict[str, _Any]] | None:
    """Return (code, message, detail) when a capability result failed.

    Results without an explicit failure code/status are treated as successful
    raw payloads for compatibility with capabilities that return bare data.
    """
    if not isinstance(result, dict):
        return None
    status = str(result.get("status", "")).strip().lower()
    code = result.get("code")
    if status not in _FAILURE_STATUSES and code is None:
        return None
    failure_code = str(code or status.upper() or "CAPABILITY_FAILED")
    message = str(result.get("message") or result.get("error") or "Client capability failed")
    return (failure_code, message, result)


def _require_ok(result: _Any, capability: str) -> _Any:
    failure = _failure(result)
    if failure is not None:
        code, message, detail = failure
        raise CapabilityError(capability, code, message, detail)
    return result.get("result", result) if isinstance(result, dict) else result


# Capability names accepted by the client mod. Keep this aligned with
# PjbClientMod.registerCapabilities() plus sandbox-only permissions.
_KNOWN_CAPABILITIES = frozenset({
    "animate.start", "animate.stop",
    "audio.play", "audio.stop",
    "audio.stream.pause", "audio.stream.resume", "audio.stream.set_volume",
    "audio.stream.start", "audio.stream.stop",
    "chat.send", "chat.send.client",
    "client.pref.get", "client.pref.set",
    "draw.2d.circle", "draw.2d.image.remove", "draw.2d.image.show",
    "draw.2d.image.update", "draw.2d.line", "draw.2d.rect",
    "draw.2d.remove", "draw.2d.text", "draw.2d.update",
    "draw.3d.ball", "draw.3d.image", "draw.3d.line",
    "draw.3d.rect", "draw.3d.text",
    "entities.list", "entities.query",
    "event.subscriptions.off", "event.subscriptions.on",
    "events.keybind", "events.keydown", "events.keyup",
    "events.mouse.button", "events.mouse.move",
    "events.network.custom_recv",
    "keybinds.register", "keybinds.unregister",
    "logger.error", "logger.info", "logger.warn",
    "metrics.get",
    "microphone.get_state", "microphone.level.subscribe",
    "microphone.level.unsubscribe", "microphone.set_mute",
    "microphone.start", "microphone.stop", "microphone.vad.set",
    "network.custom.send", "particles.spawn", "raycast.cast",
    "script.control.reload", "script.control.start", "script.control.stop", "script.run",
    "texture.atlas.create", "texture.destroy", "texture.upload",
    "ui.close", "ui.create", "ui.destroy", "ui.open", "ui.prompt.confirm",
    "voice.subscribe", "voice.unsubscribe",
    # Sandbox-only permissions
    "inventory.clear", "inventory.get", "inventory.list", "inventory.set",
    "menu.close", "menu.create", "menu.open", "menu.add", "menu.addTooltip", "menu.add_tooltip",
    "server.request", "storage.delete", "storage.get", "storage.list", "storage.set",
})

_MENU_COMPONENT_TYPES = frozenset({
    "button", "label", "checkbox", "slider", "textbox", "progress",
    "dropdown", "listbox", "image", "iconbutton", "icon_button",
    "toggle", "spinner", "colorpicker", "canvas", "tabs", "panel",
})


def _validate_capability(name: object) -> str:
    """Validate a client capability name, raising ValueError if invalid."""
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Client capability name must be a non-empty string")
    value = name.strip()
    if value in _KNOWN_CAPABILITIES:
        return value
    if value.startswith("player._rw.") and len(value) > len("player._rw."):
        return value
    if value.startswith("player.") and len(value) > len("player.") and not value.startswith("player._rw."):
        return value
    if value.startswith("menu.add_"):
        component_type = value[len("menu.add_"):]
        if component_type in _MENU_COMPONENT_TYPES:
            return value
    raise ValueError(f"Unknown client capability: {value!r}")


def _validate_capabilities(capabilities: object) -> list[str]:
    if not isinstance(capabilities, (list, tuple)):
        raise ValueError("Capabilities must be a list of strings")
    return [_validate_capability(capability) for capability in capabilities]

class ClientModSession:
    """High-level client_mod interface scoped to a single player."""

    __slots__ = ("player",)

    def __init__(self, player: _Any) -> None:
        """Initialize the instance."""
        self.player = player

    @_async_task
    async def is_available(self) -> bool:
        """Whether the client mod session is connected and bound."""
        value = await _connection.call(target="client_mod", method="isAvailable", args=[self.player])
        return bool(value)

    @_async_task
    async def command(self, capability: str, args: dict[str, _Any] | None = None,
            handle: str | None = None, timeout_ms: int = 1000) -> dict[str, _Any]:
        """Command."""
        capability = _validate_capability(capability)
        if args is not None and not isinstance(args, dict):
            raise ValueError("Client capability args must be a dict or None")
        if handle is not None and not isinstance(handle, str):
            raise ValueError("Client capability handle must be a string or None")
        if not isinstance(timeout_ms, int) or timeout_ms <= 0:
            raise ValueError("timeout_ms must be a positive integer")
        if capability.startswith("script.control."):
            granted = await _connection.call(target="client_mod", method="getPermissions", args=[self.player])
            if not isinstance(granted, (list, tuple)) or capability not in granted:
                await self.set_permissions([capability], reason="Server script control", remember_prompt=True)
        result = await _connection.call(
            target="client_mod",
            method="sendCommand",
            args=[self.player, capability, args or {}, handle, timeout_ms],
        )
        return result if isinstance(result, dict) else {"status": "ok", "result": result}

    @_async_task
    async def data(self, channel: str, payload: dict[str, _Any] | None = None,
            timeout_ms: int = 1000) -> dict[str, _Any]:
        """Data."""
        result = await _connection.call(
            target="client_mod",
            method="sendData",
            args=[self.player, channel, payload or {}, timeout_ms],
        )
        return result if isinstance(result, dict) else {"status": "ok", "result": result}

    @_async_task
    async def register_script(self, name: str, source: str, auto_start: bool = True,
            metadata: dict[str, _Any] | None = None, timeout_ms: int = 2000) -> dict[str, _Any]:
        """Register script."""
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Client script name must be a non-empty string")
        if not isinstance(source, (str, bytes)):
            raise ValueError("Client script source must be a string or bytes")
        if metadata is not None and not isinstance(metadata, dict):
            raise ValueError("Client script metadata must be a dict or None")
        checked_metadata = dict(metadata or {})
        script_format = str(checked_metadata.get("format", checked_metadata.get("kind", checked_metadata.get("language", "js")))).lower()
        if script_format not in ("js", "javascript", "wasm"):
            raise ValueError(f"Unsupported client script format: {script_format!r}")
        if "capabilities" in checked_metadata:
            checked_metadata["capabilities"] = _validate_capabilities(checked_metadata["capabilities"])
        result = await _connection.call(
            target="client_mod",
            method="registerGlobalScript",
            args=[name, source, auto_start, checked_metadata, checked_metadata.get("capabilities", [])],
        )
        try:
            await _connection.call(target="client_mod", method="syncScripts", args=[self.player])
        except Exception:
            pass
        return result if isinstance(result, dict) else {"status": "ok", "result": result}

    @_async_task
    async def set_permissions(self, capabilities: list[str], reason: str | None = None,
            remember_prompt: bool = True, timeout_ms: int = 60_000) -> dict[str, _Any]:
        """Set permissions."""
        capabilities = _validate_capabilities(capabilities)
        if not isinstance(timeout_ms, int) or timeout_ms <= 0:
            raise ValueError("timeout_ms must be a positive integer")
        result = await _connection.call(
            target="client_mod",
            method="setPermissions",
            args=[
                self.player,
                capabilities,
                reason or "",
                remember_prompt,
                timeout_ms,
            ],
        )
        return result if isinstance(result, dict) else {"status": "ok", "result": result}

    @_async_task
    async def get_permissions(self) -> list[str]:
        """Get permissions."""
        result = await _connection.call(target="client_mod", method="getPermissions", args=[self.player])
        if isinstance(result, list):
            return [str(value) for value in result]
        return []

    @_async_task
    async def raycast(self, max_distance: float = 64.0, include_fluids: bool = False,
            timeout_ms: int = 1000) -> dict[str, _Any]:
        """Raycast."""
        args = {"max_distance": max_distance, "include_fluids": include_fluids}
        return await self.command("raycast.cast", args, timeout_ms=timeout_ms)

    @_async_task
    async def entities_list(self, query: dict[str, _Any] | None = None,
            timeout_ms: int = 1000) -> dict[str, _Any]:
        """Entities list."""
        return await self.command("entities.list", query or {}, timeout_ms=timeout_ms)

    @_async_task
    async def entities_query(self, query: dict[str, _Any] | None = None,
            timeout_ms: int = 1000) -> dict[str, _Any]:
        """Entities query."""
        return await self.command("entities.query", query or {}, timeout_ms=timeout_ms)

    @_async_task
    async def particles_spawn(self, particle: str = "minecraft:smoke", x: float | None = None,
            y: float | None = None, z: float | None = None, vx: float = 0.0, vy: float = 0.0,
            vz: float = 0.0, count: int = 1, spread: float = 0.0, timeout_ms: int = 1000) -> dict[str, _Any]:
        """Particles spawn."""
        args: dict[str, _Any] = {
            "particle": particle,
            "vx": vx,
            "vy": vy,
            "vz": vz,
            "count": count,
            "spread": spread,
        }
        if x is not None:
            args["x"] = float(x)
        if y is not None:
            args["y"] = float(y)
        if z is not None:
            args["z"] = float(z)
        return await self.command("particles.spawn", args, timeout_ms=timeout_ms)

    @_async_task
    async def metrics_get(self, timeout_ms: int = 1000) -> dict[str, _Any]:
        """Metrics get."""
        return await self.command("metrics.get", {}, timeout_ms=timeout_ms)

    @_async_task
    async def stream_audio_file(self, path: str, stream_id: str | None = None,
            sample_rate: int = 48000, channels: int = 2, chunk_size: int = 4096,
            stop_when_done: bool = True) -> dict[str, _Any]:
        """Stream audio file."""
        args: dict[str, _Any] = {"sample_rate": sample_rate, "channels": channels}
        if stream_id is not None:
            args["stream_id"] = stream_id

        res = await self.command("audio.stream.start", args)
        if res.get("status") != "ok":
            return res
        sid = res.get("stream_id") or stream_id or ""

        use_msgpack = _has_msgpack()
        if _shutil.which("ffmpeg") is None and not path.lower().endswith(".wav"):
            return {"status": "fail", "message": "ffmpeg not available to decode file", "code": "NO_FFMPEG"}

        cmd = ["ffmpeg", "-i", path, "-f", "s16le", "-acodec", "pcm_s16le",
               "-ac", str(channels), "-ar", str(sample_rate), "-hide_banner", "-loglevel", "error", "-"]
        try:
            proc = await _asyncio.create_subprocess_exec(
                *cmd,
                stdout=_asyncio.subprocess.PIPE,
                stderr=_asyncio.subprocess.PIPE,
            )
            if proc.stdout is None:
                proc.terminate()
                try:
                    await _asyncio.wait_for(proc.wait(), timeout=2.0)
                except _asyncio.TimeoutError:
                    proc.kill()
                    await proc.wait()

                return {
                    "status": "fail",
                    "message": "Failed to open ffmpeg stdout",
                    "code": "FFMPEG_START_FAILED",
                }

            while True:
                chunk = await proc.stdout.read(chunk_size)
                if not chunk:
                    break
                if use_msgpack:
                    await self.data("audio_stream_chunk", {"stream_id": sid, "data": chunk})
                else:
                    await self.data("audio_stream_chunk", {
                        "stream_id": sid,
                        "data_b64": _base64.b64encode(chunk).decode("ascii"),
                    })

            await proc.wait()
            return {"status": "ok", "stream_id": sid}
        finally:
            if stop_when_done:
                await self.command("audio.stream.stop", {"stream_id": sid})

    @_async_task
    async def stream_audio_generator(self,
            gen: _Callable[[], _AsyncIterable[bytes] | _Iterable[bytes]] | _AsyncIterable[bytes] | _Iterable[bytes],
            stream_id: str | None = None, sample_rate: int = 48000, channels: int = 2,
            chunk_size: int = 4096, stop_when_done: bool = True) -> dict[str, _Any]:
        """Stream audio generator."""
        args: dict[str, _Any] = {"sample_rate": sample_rate, "channels": channels}
        if stream_id is not None:
            args["stream_id"] = stream_id

        res = await self.command("audio.stream.start", args)
        if res.get("status") != "ok":
            return res
        sid = res.get("stream_id") or stream_id or ""
        use_msgpack = _has_msgpack()
        try:
            produced = gen() if callable(gen) else gen
            if hasattr(produced, "__aiter__"):
                async_iter = _cast(_AsyncIterable[bytes], produced)
                async for chunk in async_iter:
                    if not chunk:
                        continue
                    if use_msgpack:
                        await self.data("audio_stream_chunk", {"stream_id": sid, "data": chunk})
                    else:
                        await self.data("audio_stream_chunk", {
                            "stream_id": sid,
                            "data_b64": _base64.b64encode(chunk).decode("ascii"),
                        })
            else:
                loop = _asyncio.get_event_loop()
                sentinel = object()
                q: "_asyncio.Queue[bytes | object]" = _asyncio.Queue(maxsize=16)
                sync_iter = _cast(_Iterable[bytes], produced)
                producer_errors: list[BaseException] = []

                def producer() -> None:
                    """Producer."""
                    try:
                        for chunk in sync_iter:
                            if not chunk:
                                continue
                            fut = _asyncio.run_coroutine_threadsafe(q.put(chunk), loop)
                            fut.result(timeout=10.0)
                    except Exception as exc:
                        producer_errors.append(exc)
                    finally:
                        try:
                            _asyncio.run_coroutine_threadsafe(q.put(sentinel), loop).result(timeout=2.0)
                        except Exception:
                            pass

                fut = loop.run_in_executor(None, producer)
                timeout_exc: _asyncio.TimeoutError | None = None
                try:
                    while True:
                        chunk = await _asyncio.wait_for(q.get(), timeout=10.0)
                        if chunk is sentinel:
                            break
                        if not isinstance(chunk, (bytes, bytearray)):
                            continue
                        if use_msgpack:
                            await self.data("audio_stream_chunk", {"stream_id": sid, "data": chunk})
                        else:
                            await self.data("audio_stream_chunk", {
                                "stream_id": sid,
                                "data_b64": _base64.b64encode(chunk).decode("ascii"),
                            })
                except _asyncio.TimeoutError as exc:
                    timeout_exc = exc
                finally:
                    try:
                        await _asyncio.wait_for(fut, timeout=2.0)
                    except _asyncio.TimeoutError as exc:
                        if timeout_exc is None and not producer_errors:
                            raise TimeoutError("Audio producer thread did not finish in time") from exc

                if producer_errors:
                    raise RuntimeError("Audio stream producer failed") from producer_errors[0]
                if timeout_exc is not None:
                    raise TimeoutError("Timed out waiting for audio stream chunks") from timeout_exc

            return {"status": "ok", "stream_id": sid}
        finally:
            if stop_when_done:
                await self.command("audio.stream.stop", {"stream_id": sid})

    @_async_task
    async def mic_set_mute(self, muted: bool = True, timeout_ms: int = 1000) -> dict[str, _Any]:
        """Mic set mute."""
        return await self.command(
            "microphone.set_mute", {"muted": muted}, timeout_ms=timeout_ms
        )

    @_async_task
    async def mic_get_state(self, timeout_ms: int = 1000) -> dict[str, _Any]:
        """Mic get state."""
        return await self.command("microphone.get_state", {}, timeout_ms=timeout_ms)

    @_async_task
    async def mic_level_subscribe(self, stream_id: str, interval_ms: int = 250,
            timeout_ms: int = 1000) -> dict[str, _Any]:
        """Mic level subscribe."""
        return await self.command(
            "microphone.level.subscribe",
            {"stream_id": stream_id, "interval_ms": interval_ms},
            timeout_ms=timeout_ms,
        )

    @_async_task
    async def mic_level_unsubscribe(self, stream_id: str, timeout_ms: int = 1000) -> dict[str, _Any]:
        """Mic level unsubscribe."""
        return await self.command(
            "microphone.level.unsubscribe",
            {"stream_id": stream_id},
            timeout_ms=timeout_ms,
        )

    @_async_task
    async def mic_vad_set(self, enabled: bool, threshold: float = 0.02,
            min_speech_ms: int = 200, timeout_ms: int = 1000) -> dict[str, _Any]:
        """Mic vad set."""
        return await self.command(
            "microphone.vad.set",
            {
                "enabled": enabled,
                "threshold": threshold,
                "min_speech_ms": min_speech_ms,
            },
            timeout_ms=timeout_ms,
        )

    @_async_task
    async def audio_stream_set_volume(self, stream_id: str, volume: float = 1.0,
            timeout_ms: int = 1000) -> dict[str, _Any]:
        """Audio stream set volume."""
        return await self.command(
            "audio.stream.set_volume",
            {"stream_id": stream_id, "volume": volume},
            timeout_ms=timeout_ms,
        )

    @_async_task
    async def audio_stream_pause(self, stream_id: str, timeout_ms: int = 1000) -> dict[str, _Any]:
        """Audio stream pause."""
        return await self.command(
            "audio.stream.pause", {"stream_id": stream_id}, timeout_ms=timeout_ms
        )

    @_async_task
    async def audio_stream_resume(self, stream_id: str, timeout_ms: int = 1000) -> dict[str, _Any]:
        """Audio stream resume."""
        return await self.command(
            "audio.stream.resume", {"stream_id": stream_id}, timeout_ms=timeout_ms
        )

    @_async_task
    async def voice_subscribe(self, stream_id: str, source_player: str | None = None,
            mix: bool = False, timeout_ms: int = 1000) -> dict[str, _Any]:
        """Voice subscribe."""
        args = {
            "stream_id": stream_id,
            "source_player": source_player or "",
            "mix": mix,
        }
        return await self.command("voice.subscribe", args, timeout_ms=timeout_ms)

    @_async_task
    async def voice_unsubscribe(self, stream_id: str, timeout_ms: int = 1000) -> dict[str, _Any]:
        """Voice unsubscribe."""
        return await self.command(
            "voice.unsubscribe", {"stream_id": stream_id}, timeout_ms=timeout_ms
        )

    @_async_task
    async def ui_prompt_confirm(self, title: str | None = None, message: str | None = None,
            remember_option: bool = False, timeout_ms: int = 60000) -> dict[str, _Any]:
        """Ui prompt confirm."""
        args = {
            "title": title or "",
            "message": message or "",
            "remember_option": remember_option,
            "timeout_ms": timeout_ms,
        }
        return await self.command("ui.prompt.confirm", args, timeout_ms=timeout_ms)

    @_async_task
    async def client_pref_set(self, key: str, value: _Any, timeout_ms: int = 1000) -> dict[str, _Any]:
        """Client pref set."""
        return await self.command(
            "client.pref.set", {"key": key, "value": value}, timeout_ms=timeout_ms
        )

    @_async_task
    async def client_pref_get(self, key: str, timeout_ms: int = 1000) -> dict[str, _Any]:
        """Client pref get."""
        return await self.command(
            "client.pref.get", {"key": key}, timeout_ms=timeout_ms
        )

class ClientMod:
    """High-level client_mod entrypoint.

    Use `client_mod.session(player)` to obtain a per-player API object.
    """

    __slots__ = ()

    def session(self, player: _Any) -> ClientModSession:
        """Session."""
        return ClientModSession(player)

    def for_player(self, player: _Any) -> ClientModSession:
        """For player."""
        return ClientModSession(player)

    def player(self, player: _Any) -> ClientModSession:
        """Player."""
        return ClientModSession(player)

    def register_status_script(self, name: str, source: str,
            capabilities: list[str] | None = None,
            metadata: dict[str, _Any] | None = None) -> bool:
        """Advertise a client script in the custom server-list ping."""
        name = _validate_text("name", name)
        if not isinstance(source, str):
            raise TypeError("source must be a string")
        checked_caps = _validate_capabilities(capabilities or [])
        if metadata is not None and not isinstance(metadata, dict):
            raise ValueError("metadata must be a dict or None")
        result = _connection.call_sync(target="client_mod", method="registerStatusScript",
                args=[name, source, metadata or {}, checked_caps])
        return bool(result)

    def unregister_status_script(self, name: str) -> bool:
        """Remove a script advertised in the custom ping."""
        result = _connection.call_sync(target="client_mod", method="unregisterStatusScript",
                args=[_validate_text("name", name)])
        return bool(result)

    def register_permissions(self, capabilities: list[str]) -> bool:
        """Register permissions for status and join capability requests."""
        checked = _validate_capabilities(capabilities)
        result = _connection.call_sync(target="client_mod", method="registerStatusPermissions",
                args=[checked])
        return bool(result)

    def register_status_permissions(self, capabilities: list[str]) -> bool:
        """Deprecated alias for register_permissions."""
        return self.register_permissions(capabilities)

    def unregister_permissions(self, capabilities: list[str]) -> bool:
        """Remove registered permissions."""
        checked = _validate_capabilities(capabilities)
        result = _connection.call_sync(target="client_mod", method="unregisterStatusPermissions",
                args=[checked])
        return bool(result)

    def unregister_status_permissions(self, capabilities: list[str]) -> bool:
        """Deprecated alias for unregister_permissions."""
        return self.unregister_permissions(capabilities)

    def register_resource(self, name: str, data: str | bytes,
            content_type: str | None = None) -> bool:
        """Register a client-fetchable resource."""
        name = _validate_text("name", name)
        if isinstance(data, bytes):
            encoded = _base64.b64encode(data).decode("ascii")
        elif isinstance(data, str):
            encoded = data
        else:
            raise TypeError("resource data must be str or bytes")
        result = _connection.call_sync(target="client_mod", method="registerResource",
                args=[name, encoded, content_type or "application/octet-stream"])
        return bool(result)

    def unregister_resource(self, name: str) -> bool:
        """Remove a registered resource."""
        result = _connection.call_sync(target="client_mod", method="unregisterResource",
                args=[_validate_text("name", name)])
        return bool(result)

    def on_status_request(self, handler: _Callable[[_Any], _Any]) -> _Callable[[_Any], _Any]:
        """Receive a notification when a custom server-list ping arrives.

        Register advertised entries with ``register_status_script`` and
        ``register_status_permissions`` at startup; this event is a notification
        and does not replace the current ping response synchronously.
        """
        _ensure_status_subscription()

        def _wrapper(payload: _Any) -> _Any:
            parsed = getattr(payload, "fields", payload)
            if isinstance(parsed, dict):
                data = {
                    "remote": parsed.get("remote"),
                    "client": parsed.get("client"),
                }
                return handler(ClientEvent("status", data, payload))
            return handler(payload)

        _connection.on("client_mod_status_request", _wrapper)
        return _wrapper

    def register_script(self, name: str, source: str, auto_start: bool = True,
            metadata: dict[str, _Any] | None = None) -> dict[str, _Any]:
        """Register a client script on the server for all future joins.

        The server sends a hash manifest on join; the client only requests source
        when its cached copy is missing or changed.
        """
        name = _validate_text("name", name)
        if not isinstance(source, str):
            raise TypeError("source must be a string")
        if metadata is not None and not isinstance(metadata, dict):
            raise ValueError("metadata must be a dict or None")
        checked = dict(metadata or {})
        caps = _validate_capabilities(checked.get("capabilities", []) or [])
        checked["capabilities"] = caps
        result = _connection.call_sync(target="client_mod", method="registerGlobalScript",
                args=[name, source, bool(auto_start), checked, caps])
        return result if isinstance(result, dict) else {"status": "ok", "result": result}

    @_async_task
    async def sync_scripts(self, player: _Any) -> bool:
        """Send the current server script manifest to an online client."""
        return bool(await _connection.call(target="client_mod", method="syncScripts", args=[player]))

    @_async_task
    async def request_permissions(self, player: _Any, capabilities: list[str],
            reason: str | None = None, remember_prompt: bool = True,
            timeout_ms: int = 60_000) -> dict[str, _Any]:
        """Request additional capabilities at runtime (opens the consent UI)."""
        capabilities = _validate_capabilities(capabilities)
        return await ClientModSession(player).set_permissions(capabilities, reason,
                remember_prompt, timeout_ms)

    @_async_task
    async def register_request_data(self, key: str, value: _Any) -> bool:
        """Register request data."""
        result = await _connection.call(target="client_mod", method="registerRequestData", args=[key, value])
        return bool(result)

    @_async_task
    async def unregister_request_data(self, key: str) -> bool:
        """Unregister request data."""
        result = await _connection.call(target="client_mod", method="unregisterRequestData", args=[key])
        return bool(result)

    def on_client_data(self, handler: _Callable[[_Any], _Any]) -> _Callable[[_Any], _Any]:
        """On client data."""
        _ensure_data_subscription()

        def _wrapper(payload: _Any) -> _Any:
            """Wrapper."""
            try:
                parsed = payload
                if hasattr(payload, "fields"):
                    parsed = payload.fields

                if isinstance(parsed, dict):
                    inner = parsed.get("data", parsed)
                    channel = None
                    data_obj = None
                    if isinstance(inner, dict):
                        if "channel" in inner and "payload" in inner:
                            channel = inner.get("channel")
                            data_obj = inner.get("payload")
                        elif "event" in inner and isinstance(inner.get("data"), dict):
                            nested = inner.get("data")
                            if isinstance(nested, dict):
                                channel = nested.get("channel")
                                data_obj = nested.get("payload")
                        else:
                            data_obj = inner
                    else:
                        data_obj = inner

                    return handler(ClientEvent(channel, data_obj, payload))
            except Exception:
                pass

            return handler(payload)

        _connection.on("client_mod_data", _wrapper)
        return handler

    def on_permission_change(self, handler: _Callable[[_Any], _Any]) -> _Callable[[_Any], _Any]:
        """On permission change."""
        _ensure_permission_subscription()
        _connection.on("client_mod_permission", handler)
        return handler

client = ClientMod()

__all__ = [
    "CapabilityError",
    "ClientEvent",
    "ClientMod",
    "ClientModSession",
    "RichGradient",
    "RichLine",
    "RichMotdText",
    "RichSpan",
    "StatusResponse",
    "client",
]
