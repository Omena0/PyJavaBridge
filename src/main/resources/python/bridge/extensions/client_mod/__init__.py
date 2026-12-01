"""Client mod extension: typed, per-player access to the PJB client mod.

Quick start::

    from bridge.extensions.client_mod import client

    session = client.session(player)
    hit = await session.world.raycast(max_distance=32)
    await session.audio.play_file("intro.wav")

Public names are listed in ``__all__``. Everything else in this package is internal.
"""
from __future__ import annotations

from .audio import Audio, AudioSource
from .errors import (
    CapabilityError,
    ClientModError,
    ClientTimeoutError,
    InvalidArgumentError,
    PermissionDeniedError,
    SessionUnavailableError,
)
from .events import Event, EventHandler
from .manager import ClientInfo, ClientMod, client
from .microphone import Microphone, MicrophoneState
from .voice import Voice
from .motd import MAX_MOTD_LINES, RichGradient, RichLine, RichMotdText, RichSpan, StatusResponse
from .permissions import Permissions
from .prefs import Prefs
from .registry import RequestDataRegistry, ResourceRegistry, ScriptRegistry, StatusRegistry
from .session import ClientSession
from .types import Err, JsonObject, JsonValue, Ok, Result, ClientTask
from .ui import ConfirmResult, Ui
from .world import World
from .config import Defaults

__all__ = [
    # Entry point
    "client",
    "ClientMod",
    "ClientInfo",
    "Defaults",
    "ClientSession",
    # Feature namespaces
    "Audio",
    "AudioSource",
    "Permissions",
    "Prefs",
    "Ui",
    "ConfirmResult",
    "World",
    "Microphone",
    "MicrophoneState",
    "Voice",
    # Server-wide registries
    "StatusRegistry",
    "ScriptRegistry",
    "ResourceRegistry",
    "RequestDataRegistry",
    # Events
    "Event",
    "EventHandler",
    # Server-list status
    "StatusResponse",
    "RichMotdText",
    "RichLine",
    "RichSpan",
    "RichGradient",
    "MAX_MOTD_LINES",
    # Results and values
    "ClientTask",
    "Result",
    "Ok",
    "Err",
    "JsonValue",
    "JsonObject",
    # Errors
    "ClientModError",
    "SessionUnavailableError",
    "ClientTimeoutError",
    "InvalidArgumentError",
    "CapabilityError",
    "PermissionDeniedError",
]
