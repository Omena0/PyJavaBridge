"""The only module that talks to the bridge connection.

Every public call in this package reduces to one of the coroutines here. They own
request ids, timeout conversion, debug logging, and unwrapping of the client's
``{"status": ..., "result": ...}`` envelope into typed failures.
"""
from __future__ import annotations

import itertools
import logging
import time
from collections.abc import Iterable, Mapping
from typing import TYPE_CHECKING

from . import _runtime
from .capabilities import validate_capabilities, validate_capability
from .config import DEFAULTS
from .errors import CapabilityError, InvalidArgumentError, PermissionDeniedError
from .types import JsonObject, JsonValue, as_mapping, as_sequence

if TYPE_CHECKING:
    from bridge.wrappers import Player

__all__ = [
    "TARGET",
    "as_object",
    "call_sync",
    "command",
    "get_permissions",
    "is_granted",
    "is_available",
    "remove_request_data",
    "send_data",
    "seconds_to_ms",
    "set_permissions",
    "set_request_data",
    "sync_scripts",
]

TARGET = "client_mod"
LOG = logging.getLogger("bridge.client_mod")
_request_ids = itertools.count(1)
_FAILURE_STATUSES = frozenset({"fail", "failed", "error", "denied", "timeout"})


def seconds_to_ms(value: object, default: float, name: str) -> int:
    """Convert an optional timeout in seconds to whole milliseconds.

    Args:
        value: The caller's timeout, or ``None`` to use ``default``.
        default: Fallback timeout in seconds.
        name: Argument name used in the error message.

    Returns:
        The timeout in milliseconds, at least 1.

    Raises:
        InvalidArgumentError: If the timeout is not a positive number.
    """
    seconds: object = default if value is None else value
    if isinstance(seconds, bool) or not isinstance(seconds, (int, float)) or seconds <= 0:
        raise InvalidArgumentError(f"{name} must be a positive number of seconds, got {value!r}")
    return max(1, round(seconds * 1000))


def as_object(value: object) -> JsonObject:
    """Wrap a raw bridge value as a JSON object. Non-mapping values become ``{"value": ...}``."""
    mapping = as_mapping(value)
    if mapping is not None:
        return {key: _json(item) for key, item in mapping.items()}
    return {"value": _json(value)}


def _json(value: object) -> JsonValue:
    """Narrow a bridge value to JSON. Unsupported types are rendered as strings."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    mapping = as_mapping(value)
    if mapping is not None:
        return {key: _json(item) for key, item in mapping.items()}
    sequence = as_sequence(value)
    if sequence is not None:
        return [_json(item) for item in sequence]
    return str(value)


def _unwrap(capability: str, value: object) -> JsonObject:
    """Interpret a client response envelope.

    ``{"status": "ok", "result": {...}}`` returns the inner mapping. Failure envelopes
    raise. Bare mappings without a status are returned as-is.
    """
    envelope = as_mapping(value)
    if envelope is None:
        return {"value": _json(value)}
    status = str(envelope.get("status", "")).strip().lower()
    code = envelope.get("code")
    if status == "ok":
        inner = envelope.get("result")
        return as_object(inner) if inner is not None else {}
    if status in _FAILURE_STATUSES or code is not None:
        failure_code = str(code or status.upper() or "CAPABILITY_FAILED")
        message = str(envelope.get("message") or envelope.get("error") or "client capability failed")
        detail = as_object(envelope)
        if failure_code == "PERMISSION_DENIED":
            raise PermissionDeniedError(capability, failure_code, message, detail)
        raise CapabilityError(capability, failure_code, message, detail)
    return as_object(envelope)


async def _invoke(method: str, args: list[object], label: str) -> object:
    """Send one request to the client-mod service and log it when debugging is on."""
    request_id = next(_request_ids)
    started = time.perf_counter()
    if DEFAULTS.debug:
        LOG.debug("#%d -> %s", request_id, label)
    try:
        value: object = await _runtime.connection().call(method, args=args, target=TARGET)
    except Exception as exc:
        if DEFAULTS.debug:
            LOG.debug("#%d !! %s: %s", request_id, label, exc)
        raise
    if DEFAULTS.debug:
        LOG.debug("#%d <- %s (%.1f ms)", request_id, label, (time.perf_counter() - started) * 1000.0)
    return value


def call_sync(method: str, args: list[object]) -> object:
    """Send a request synchronously and return the raw response.

    Used only for registrations that must take effect before the caller continues.
    """
    return _runtime.connection().call_sync(method, args=args, target=TARGET)


async def is_available(player: Player) -> bool:
    """Whether the player has a bound client-mod session."""
    return bool(await _invoke("isAvailable", [player], "isAvailable"))


async def get_permissions(player: Player) -> list[str]:
    """Capabilities the player has granted to this session."""
    values = as_sequence(await _invoke("getPermissions", [player], "getPermissions"))
    if values is None:
        return []
    return [str(item) for item in values]


async def is_granted(player: Player, capability: str) -> bool:
    """Whether ``capability`` is currently granted to the player."""
    return validate_capability(capability) in await get_permissions(player)


async def set_permissions(
    player: Player,
    capabilities: Iterable[str],
    reason: str | None,
    remember: bool,
    timeout: float | None,
) -> JsonObject:
    """Ask the player to grant capabilities. Opens the consent UI on the client."""
    names = validate_capabilities(capabilities)
    prompt_ms = seconds_to_ms(timeout, DEFAULTS.prompt_timeout, "timeout")
    value = await _invoke(
        "setPermissions",
        [player, names, reason or "", remember, prompt_ms],
        "setPermissions " + ",".join(names),
    )
    return _unwrap("setPermissions", value)


async def command(
    player: Player,
    capability: str,
    args: Mapping[str, JsonValue] | None = None,
    *,
    handle: str | None = None,
    timeout: float | None = None,
) -> JsonObject:
    """Invoke a client capability and return its result.

    ``script.control.*`` capabilities first ask the player for consent when it has not
    been granted yet, so a script can always call them after a single consent prompt.

    Raises:
        InvalidArgumentError: If the capability name or timeout is invalid.
        PermissionDeniedError: If the client reports the permission is missing.
        CapabilityError: If the client reports any other failure.
        ClientTimeoutError: If the client does not answer in time.
    """
    name = validate_capability(capability)
    timeout_ms = seconds_to_ms(timeout, DEFAULTS.timeout, "timeout")
    if name.startswith("script.control.") and not await is_granted(player, name):
        await set_permissions(player, [name], "Server script control", True, None)
    value = await _invoke("sendCommand", [player, name, dict(args or {}), handle, timeout_ms], name)
    return _unwrap(name, value)


async def send_data(
    player: Player,
    channel: str,
    payload: Mapping[str, object] | None = None,
    *,
    timeout: float | None = None,
) -> JsonObject:
    """Send a custom data message on ``channel`` to the player's client mod.

    The payload may contain ``bytes`` values; they are encoded by the transport codec.
    """
    if not channel.strip():
        raise InvalidArgumentError("channel must be a non-empty string")
    timeout_ms = seconds_to_ms(timeout, DEFAULTS.timeout, "timeout")
    value = await _invoke("sendData", [player, channel, dict(payload or {}), timeout_ms], "sendData " + channel)
    return _unwrap(channel, value)


async def sync_scripts(player: Player) -> bool:
    """Send the current client script manifest to the player. Returns whether the send was accepted."""
    return bool(await _invoke("syncScripts", [player], "syncScripts"))


async def set_request_data(key: str, value: object) -> bool:
    """Store a value the client may read through its request-data channel."""
    return bool(await _invoke("registerRequestData", [key, value], "registerRequestData " + key))


async def remove_request_data(key: str) -> bool:
    """Remove a value stored with :func:`set_request_data`."""
    return bool(await _invoke("unregisterRequestData", [key], "unregisterRequestData " + key))
