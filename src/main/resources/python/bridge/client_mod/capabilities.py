"""Capability name validation.

The client-mod Java side registers each capability by name. Names are checked here
so a typo fails in the script with a clear message instead of as a remote failure.
"""
from __future__ import annotations

from collections.abc import Iterable

from .errors import InvalidArgumentError

__all__ = ["KNOWN_CAPABILITIES", "validate_capability", "validate_capabilities"]

KNOWN_CAPABILITIES: frozenset[str] = frozenset({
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

_MENU_COMPONENT_TYPES: frozenset[str] = frozenset({
    "button", "label", "checkbox", "slider", "textbox", "progress",
    "dropdown", "listbox", "image", "iconbutton", "icon_button",
    "toggle", "spinner", "colorpicker", "canvas", "tabs", "panel",
})

_PLAYER_PREFIX = "player."
_PLAYER_RW_PREFIX = "player._rw."
_MENU_ADD_PREFIX = "menu.add_"


def validate_capability(name: object) -> str:
    """Check a capability name and return it stripped of surrounding whitespace.

    Args:
        name: The candidate capability name.

    Returns:
        The validated capability name.

    Raises:
        InvalidArgumentError: If the name is not a known capability.
    """
    if not isinstance(name, str) or not name.strip():
        raise InvalidArgumentError("capability must be a non-empty string")
    value = name.strip()
    if value in KNOWN_CAPABILITIES:
        return value
    if value.startswith(_PLAYER_RW_PREFIX) and len(value) > len(_PLAYER_RW_PREFIX):
        return value
    if value.startswith(_PLAYER_PREFIX) and len(value) > len(_PLAYER_PREFIX):
        return value
    if value.startswith(_MENU_ADD_PREFIX) and value[len(_MENU_ADD_PREFIX):] in _MENU_COMPONENT_TYPES:
        return value
    raise InvalidArgumentError(f"unknown client capability {value!r}")


def validate_capabilities(names: Iterable[object]) -> list[str]:
    """Validate every capability name in ``names``.

    Args:
        names: Capability names to check.

    Returns:
        The validated names, in order.

    Raises:
        InvalidArgumentError: If ``names`` is a string or any name is invalid.
    """
    if isinstance(names, str):
        raise InvalidArgumentError("capabilities must be an iterable of names, not a single string")
    return [validate_capability(name) for name in names]
