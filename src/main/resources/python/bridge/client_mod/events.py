"""Event payloads and handler subscriptions for client-mod notifications."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Generic, TypeVar

from . import _runtime
from .transport import as_object
from .types import JsonObject, as_mapping

__all__ = ["Event", "EventHandler", "EventHub"]

T = TypeVar("T")

EventHandler = Callable[["Event[JsonObject]"], object]
"""A handler that receives an :class:`Event` carrying a JSON object."""

_subscribed: set[str] = set()
_subscribed_on: object | None = None


@dataclass(frozen=True, slots=True)
class Event(Generic[T]):
    """A notification delivered to a handler.

    Attributes:
        channel: The data channel for data events, ``"status"`` for status requests, or ``None``.
        data: The decoded payload.
        raw: The payload as the bridge delivered it, for debugging.
        sender: Name of the player whose client sent a data event, when known.
    """

    channel: str | None
    data: T
    raw: object
    sender: str | None = None


def ensure_subscribed(event_name: str) -> None:
    """Subscribe to a bridge event once per connection. Later calls on the same connection are no-ops."""
    global _subscribed_on
    connection = _runtime.connection()
    if connection is not _subscribed_on:
        _subscribed.clear()
        _subscribed_on = connection
    if event_name in _subscribed:
        return
    connection.subscribe(event_name, False)
    _subscribed.add(event_name)


def subscribed_events() -> frozenset[str]:
    """Bridge events this script has subscribed to."""
    return frozenset(_subscribed)


def _parsed(payload: object) -> object:
    return getattr(payload, "fields", payload)


def _data_event(payload: object) -> Event[JsonObject]:
    parsed = as_mapping(_parsed(payload))
    if parsed is None:
        return Event(channel=None, data={}, raw=payload)
    sender = _channel_name(parsed.get("player_name"))
    inner = parsed.get("data", parsed)
    inner_map = as_mapping(inner)
    if inner_map is not None:
        if "channel" in inner_map and "payload" in inner_map:
            return Event(
                channel=_channel_name(inner_map.get("channel")),
                data=as_object(inner_map.get("payload")),
                raw=payload,
                sender=sender,
            )
        nested = as_mapping(inner_map.get("data"))
        if "event" in inner_map and nested is not None:
            return Event(
                channel=_channel_name(nested.get("channel")),
                data=as_object(nested.get("payload")),
                raw=payload,
                sender=sender,
            )
    return Event(channel=None, data=as_object(inner), raw=payload, sender=sender)


def _channel_name(value: object) -> str | None:
    return None if value is None else str(value)


def status_request_event(payload: object) -> Event[JsonObject]:
    """Build the event delivered to status-request handlers."""
    parsed = as_mapping(_parsed(payload))
    data: JsonObject = {}
    if parsed is not None:
        data = {
            "remote": as_object({"v": parsed.get("remote")})["v"],
            "client": as_object({"v": parsed.get("client")})["v"],
        }
    return Event(channel="status", data=data, raw=payload)


class EventHub:
    """Decorator-style registration for client-mod events. Access it as ``client.events``::

        @client.events.on_data
        def handle(event: Event[JsonObject]) -> None:
            ...
    """

    __slots__ = ()

    def on_data(self, handler: EventHandler) -> EventHandler:
        """Call ``handler`` for every custom data message sent by a client mod.

        Send data to a client with :meth:`ClientSession.send_data`.
        """
        ensure_subscribed("client_mod_data")

        def _wrapper(payload: object) -> object:
            return handler(_data_event(payload))

        _runtime.connection().on("client_mod_data", _wrapper)
        return handler

    def on_permission_change(self, handler: EventHandler) -> EventHandler:
        """Call ``handler`` whenever a player's granted permissions change."""
        ensure_subscribed("client_mod_permission")

        def _wrapper(payload: object) -> object:
            parsed = as_mapping(_parsed(payload))
            data: JsonObject = as_object(parsed) if parsed is not None else {}
            return handler(Event(channel=None, data=data, raw=payload))

        _runtime.connection().on("client_mod_permission", _wrapper)
        return handler
