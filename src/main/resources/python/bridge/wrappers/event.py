from typing import Any

from bridge.wrappers._core import *
from bridge.wrappers._core import _connection
from bridge.wrappers.location import Location
from bridge.wrappers.world import World
class Event(ProxyBase):
    """Base event proxy."""
    def cancel(self) -> Any:
        """Cancel the event.

        The cancelled state is recorded locally before the request is sent, so code after
        ``cancel()`` in the same handler sees ``event.cancelled`` as ``True``. The request
        is written to the same socket ahead of the handler's completion, so Java applies
        the cancel before it finalises the event.
        """
        if _connection is None or not getattr(_connection, "_thread", None) or not _connection._thread.is_alive():
            raise ConnectionError("Bridge not connected")

        self.fields["__cancelled__"] = True
        event_id = self.fields.get("__event_id__")
        if event_id is not None:
            _connection.send({"type": "event_cancel", "id": event_id})
            return _connection.completed_call(None)

        return self._call("setCancelled", True)

    @property
    def cancelled(self) -> bool:
        """Whether this handler has cancelled the event."""
        return bool(self.fields.get("__cancelled__", False))

    @property
    def world(self) -> Any:
        """World from fields, or derived from location/entity/player."""
        if "world" in self.fields:
            return self.fields["world"]

        loc = self.fields.get("location")
        if loc is not None and hasattr(loc, "world") and loc.world is not None:
            return loc.world

        entity = self.fields.get("entity") or self.fields.get("player")
        if entity is not None:
            return entity.world

        return self._call_sync("world")

    @property
    def location(self) -> Any:
        """Location from fields, or derived from entity/player."""
        if "location" in self.fields:
            return self.fields["location"]

        entity = self.fields.get("entity") or self.fields.get("player")
        if entity is not None:
            return entity.location

        return self._call_sync("location")

