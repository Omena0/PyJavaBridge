"""Server-wide registries: server-list status, client scripts, resources, and request data."""
from __future__ import annotations

import base64
from collections.abc import Callable, Iterable, Mapping
from typing import TypeAlias

from . import _runtime, transport
from .capabilities import validate_capabilities
from .errors import InvalidArgumentError
from .events import Event, ensure_subscribed, status_request_event
from .motd import StatusResponse
from .types import JsonObject, JsonValue, as_sequence, task

__all__ = ["StatusRegistry", "ScriptRegistry", "ResourceRegistry", "RequestDataRegistry", "StatusHandler"]

StatusHandler: TypeAlias = Callable[
    [Event[JsonObject]],
    "StatusResponse | Mapping[str, JsonValue] | None",
]
"""A server-list ping handler. Return a :class:`StatusResponse` to replace this ping's entry, or ``None``."""

_SCRIPT_FORMATS: frozenset[str] = frozenset({"js", "javascript", "wasm"})


def _text(name: str, value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise InvalidArgumentError(f"{name} must be a non-empty string")
    return value.strip()


def _str_arg(name: str, value: object) -> str:
    if not isinstance(value, str):
        raise InvalidArgumentError(f"{name} must be a string")
    return value


class StatusRegistry:
    """Custom server-list status. Access it as ``client.status``.

    Scripts and permissions registered here are advertised in the server-list ping, so
    clients can discover them before joining.
    """

    __slots__ = ()

    def register_script(
        self,
        name: str,
        source: str,
        *,
        capabilities: Iterable[str] = (),
        metadata: JsonObject | None = None,
    ) -> bool:
        """Advertise a client script in the server-list ping.

        Args:
            name: Script name, unique per server.
            source: JavaScript source.
            capabilities: Capabilities the script needs.
            metadata: Extra metadata sent with the advertisement.

        Returns:
            ``True`` when the registry accepted the entry.
        """
        checked_name = _text("name", name)
        checked_source = _str_arg("source", source)
        caps = validate_capabilities(capabilities)
        result = transport.call_sync(
            "registerStatusScript", [checked_name, checked_source, dict(metadata or {}), caps],
        )
        return bool(result)

    def unregister_script(self, name: str) -> bool:
        """Remove a script advertised with :meth:`register_script`."""
        return bool(transport.call_sync("unregisterStatusScript", [_text("name", name)]))

    def register_permissions(self, capabilities: Iterable[str]) -> bool:
        """Advertise capabilities that join and status requests may ask for."""
        return bool(transport.call_sync("registerStatusPermissions", [validate_capabilities(capabilities)]))

    def unregister_permissions(self, capabilities: Iterable[str]) -> bool:
        """Stop advertising capabilities registered with :meth:`register_permissions`."""
        return bool(transport.call_sync("unregisterStatusPermissions", [validate_capabilities(capabilities)]))

    def on_request(self, handler: StatusHandler) -> StatusHandler:
        """Answer server-list pings, optionally replacing this ping's response.

        ``handler`` receives an :class:`Event` whose ``data`` holds ``remote`` (the pinging
        address) and ``client`` (the client's reported info). Return a
        :class:`~bridge.extensions.client_mod.StatusResponse` (or a mapping in the same
        shape) to replace the default entry for this ping, or ``None`` to keep it.

        Register the advertised scripts and permissions once at startup. Handlers run
        for every ping, so keep them fast.
        """
        ensure_subscribed("client_mod_status_request")

        def _wrapper(payload: object) -> object:
            response = handler(status_request_event(payload))
            if isinstance(response, StatusResponse):
                return response.to_json()
            return response

        _runtime.connection().on("client_mod_status_request", _wrapper)
        return handler


class ScriptRegistry:
    """Client scripts that every joining player receives. Access it as ``client.scripts``."""

    __slots__ = ()

    def register(
        self,
        name: str,
        source: str,
        *,
        auto_start: bool = True,
        capabilities: Iterable[str] = (),
        metadata: JsonObject | None = None,
    ) -> JsonObject:
        """Register a client script for all future joins.

        The server sends a hash manifest on join. The client requests source only when its
        cached copy is missing or changed. Scripts already online need
        :meth:`ClientSession.sync_scripts`.

        Args:
            name: Script name, unique per server.
            source: JavaScript or WebAssembly source.
            auto_start: Start the script when the client loads it.
            capabilities: Capabilities the script needs. Requested when it starts.
            metadata: Extra metadata. ``format`` selects ``"js"`` (default) or ``"wasm"``.

        Raises:
            InvalidArgumentError: If the name, source, format, or capabilities are invalid.
        """
        checked_name = _text("name", name)
        checked_source = _str_arg("source", source)
        meta: dict[str, JsonValue] = dict(metadata or {})
        script_format = str(meta.get("format", meta.get("kind", meta.get("language", "js")))).lower()
        if script_format not in _SCRIPT_FORMATS:
            raise InvalidArgumentError(f"unsupported client script format {script_format!r}; use 'js' or 'wasm'")
        declared: list[str] = list(capabilities)
        if not declared:
            declared = [str(item) for item in as_sequence(meta.get("capabilities")) or ()]
        caps = validate_capabilities(declared)
        meta["capabilities"] = list(caps)
        result = transport.call_sync(
            "registerGlobalScript", [checked_name, checked_source, bool(auto_start), meta, caps],
        )
        return transport.as_object(result)


def _encode_resource(data: object) -> str:
    if isinstance(data, bytes):
        return base64.b64encode(data).decode("ascii")
    if isinstance(data, str):
        return data
    raise InvalidArgumentError("resource data must be str or bytes")


class ResourceRegistry:
    """Files a client can fetch from the server. Access it as ``client.resources``."""

    __slots__ = ()

    def register(self, name: str, data: str | bytes, *, content_type: str | None = None) -> bool:
        """Make ``data`` fetchable by clients under ``name``.

        Bytes are base64-encoded for transport.
        """
        checked = _text("name", name)
        encoded = _encode_resource(data)
        return bool(transport.call_sync(
            "registerResource", [checked, encoded, content_type or "application/octet-stream"],
        ))

    def unregister(self, name: str) -> bool:
        """Remove a resource registered with :meth:`register`."""
        return bool(transport.call_sync("unregisterResource", [_text("name", name)]))


class RequestDataRegistry:
    """Values clients may read through the request-data channel. Access it as ``client.request_data``."""

    __slots__ = ()

    @task
    async def set(self, key: str, value: JsonValue) -> bool:
        """Store ``value`` under ``key`` for clients to read."""
        return await transport.set_request_data(_text("key", key), value)

    @task
    async def remove(self, key: str) -> bool:
        """Remove a value stored with :meth:`set`."""
        return await transport.remove_request_data(_text("key", key))

