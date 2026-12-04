"""Proxy wrappers — all ProxyBase subclasses that mirror Bukkit/Paper objects."""
from __future__ import annotations

import asyncio
import atexit
import inspect
import math
import threading
import sys
import uuid
from types import SimpleNamespace
from typing import Any, Callable, Dict, List, Optional, cast

from bridge.errors import BridgeError, ConnectionError
from bridge.utils import _extract_xyz
from bridge.types import *
from bridge.connection import BridgeConnection

# Injected by bridge.__init__ during _bootstrap()
_connection:BridgeConnection = None  # type: ignore[assignment]
_player_uuid_cache: Dict[str, str] = {}
_PLAYER_UUID_CACHE_MAX = 1000
_SHUTTING_DOWN = False

_SHUTTING_DOWN = False

__all__ = [
    "_connection",
    "_player_uuid_cache",
    "ProxyBase",
    "BridgeError",
    "ConnectionError",
    "EntityType",
    "Biome",
    "Difficulty",
    "GameMode",
    "Material",
    "ParticleType", # type: ignore
    "SoundEvent", # type: ignore
    "AttributeType",
    "Style", # type: ignore
    "Enchantment", # type: ignore
    "PotionEffectType", # type: ignore
    "_cache_get_player_uuid",
    "_cache_set_player_uuid",
]

def _mark_shutting_down() -> None:
    """Disable bridge calls from destructors during interpreter teardown."""
    global _SHUTTING_DOWN, _connection
    _SHUTTING_DOWN = True
    _connection = None  # type: ignore[assignment]

atexit.register(_mark_shutting_down)

# Handle reference counting: track how many Python proxy objects share each Java handle.
# Only release a handle when the last proxy referencing it is garbage collected.
_handle_refcounts: Dict[int, int] = {}
_handle_refcounts_lock = threading.Lock()

def _cache_get_player_uuid(name: str) -> Optional[str]:
    """Fetch-and-touch a cached player UUID entry."""
    value = _player_uuid_cache.pop(name, None)
    if value is not None:
        _player_uuid_cache[name] = value

    return value

def _cache_set_player_uuid(name: str, value: str) -> None:
    """Insert/update player UUID cache with bounded eviction."""
    if name in _player_uuid_cache:
        _player_uuid_cache.pop(name, None)
    elif len(_player_uuid_cache) >= _PLAYER_UUID_CACHE_MAX:
        try:
            oldest_key = next(iter(_player_uuid_cache))
            _player_uuid_cache.pop(oldest_key, None)
        except StopIteration:
            pass

    _player_uuid_cache[name] = value

def _handle_acquire(handle: Optional[int]) -> None:
    """Increment the reference count for a Java handle."""
    if _SHUTTING_DOWN:
        return

    if handle is not None:
        should_cancel_release = False
        with _handle_refcounts_lock:
            old = _handle_refcounts.get(handle, 0)
            _handle_refcounts[handle] = old + 1
            should_cancel_release = old == 0

        if should_cancel_release and _connection is not None:
            try:
                _connection._cancel_release(handle)
            except Exception:
                pass

def _handle_release(handle: Optional[int]) -> None:
    """Decrement the reference count; queue a Java-side release when it hits zero."""
    if _SHUTTING_DOWN:
        return

    if handle is None:
        return

    should_queue_release = False
    with _handle_refcounts_lock:
        count = _handle_refcounts.get(handle, 0)
        if count <= 0:
            raise RuntimeError("Cannot release zero handles.")

        if count == 1:
            _handle_refcounts.pop(handle, None)
            should_queue_release = True
        else:
            _handle_refcounts[handle] = count - 1

    if should_queue_release and _connection is not None:
        try:
            _connection._queue_release(handle)
        except Exception:
            pass

_print = __builtins__["print"] if isinstance(__builtins__, dict) else __builtins__.print  # type: ignore[index]
def print(*args: Any) -> None:
    """Print to stderr to avoid corrupting the bridge protocol."""
    _print(*args, file=sys.stderr)

class ProxyBase:
    """Base class for all proxy objects."""
    def __init__(self, handle: Optional[int] = None, type_name: Optional[str] = None, fields: Optional[Dict[str, Any]] = None, target: Optional[str] = None, ref_type: Optional[str] = None, ref_id: Optional[str] = None, **kwargs: Any) -> None:
        """Initialise a new ProxyBase."""
        if kwargs:
            if fields is None:
                fields = dict(kwargs)
            else:
                fields.update(kwargs)

        self._handle = handle
        _handle_acquire(handle)
        self._type_name = type_name
        self.fields = fields or {}
        self._target = target
        self._ref_type = ref_type
        self._ref_id = ref_id

    def __del__(self) -> None:
        """Release the proxy handle on garbage collection."""
        try:
            handle = self.__dict__.get("_handle")
            release_fn = globals().get("_handle_release")
            if callable(release_fn):
                release_fn(handle)
        except Exception:
            # Destructors must never raise during interpreter shutdown.
            pass

    def _call(self, method: str, *args: Any, **kwargs: Any) -> BridgeCall:
        """Invoke a bridge method asynchronously."""
        if _connection is None:
            raise ConnectionError("Bridge not connected")

        if self._handle is None and self._target == "ref":
            if kwargs:
                return _connection.call(method="call", args=[self._ref_type, self._ref_id, method, list(args), kwargs], target="ref")

            return _connection.call(method="call", args=[self._ref_type, self._ref_id, method, list(args)], target="ref")

        return _connection.call(method=method, args=list(args), handle=self._handle, target=self._target, **kwargs)

    def _call_ff(self, method: str, *args: Any, **kwargs: Any) -> None:
        """Invoke a bridge method without waiting for a response.

        Use only for actions that return nothing and that no later line depends on.
        The frame is queued on the connection and this returns immediately.
        """
        if _connection is None:
            raise ConnectionError("Bridge not connected")

        if self._handle is None and self._target == "ref":
            if kwargs:
                _connection.call_fire_forget(method="call", args=[self._ref_type, self._ref_id, method, list(args), kwargs], target="ref")
            else:
                _connection.call_fire_forget(method="call", args=[self._ref_type, self._ref_id, method, list(args)], target="ref")
            return None

        _connection.call_fire_forget(method=method, args=list(args), handle=self._handle, target=self._target, **kwargs)
        return None

    def _call_sync(self, method: str, *args: Any, **kwargs: Any) -> Any:
        """Invoke a bridge method synchronously and return the result."""
        if _connection is None:
            raise ConnectionError("Bridge not connected")

        if self._handle is None and self._target == "ref":
            if kwargs:
                return _connection.call_sync(method="call", args=[self._ref_type, self._ref_id, method, list(args), kwargs], target="ref")

            return _connection.call_sync(method="call", args=[self._ref_type, self._ref_id, method, list(args)], target="ref")

        return _connection.call_sync(method=method, args=list(args), handle=self._handle, target=self._target, **kwargs)

    def __getattr__(self, name: str) -> Any:
        """Resolve attribute access via the bridge."""
        return self.fields[name] if name in self.fields else BridgeMethod(self, name)

    def __setattr__(self, name: str, value: Any) -> None:
        """Set an attribute via the bridge."""
        if name.startswith("_") or name == "fields":
            super().__setattr__(name, value)
            return

        # Check for @property setters on the class hierarchy
        for cls in type(self).__mro__:
            if name in cls.__dict__:
                desc = cls.__dict__[name]
                if isinstance(desc, property) and desc.fset is not None:
                    desc.fset(self, value)
                    return
                break

        if self._handle is None and self._target == "ref":
            _connection.call(method="setAttr", args=[self._ref_type, self._ref_id, name, value], target="ref")
            return

        _connection.call(method="set_attr", handle=self._handle, field=name, value=value)

    def _field_or_call(self, field: str, method: str) -> Any:
        """Return a cached field value, or invoke the bridge method."""
        return self.fields[field] if field in self.fields else self._call(method)

    def _field_or_call_sync(self, field: str, method: str) -> Any:
        """Return a cached field value, or invoke the bridge method synchronously."""
        return self.fields[field] if field in self.fields else self._call_sync(method)

    def _invalidate_field(self, *field_names: str) -> None:
        """Remove cached field values so next access fetches fresh data from Java."""
        for name in field_names:
            self.fields.pop(name, None)

    def __eq__(self, other: object) -> bool:
        """Check equality."""
        if not isinstance(other, ProxyBase):
            return NotImplemented

        # Fast path: same handle means same Java object
        if self._handle is not None and self._handle == other._handle:
            return True

        # Compare by UUID if both have one (entities/players)
        s_uuid = self.fields.get("uuid")
        o_uuid = other.fields.get("uuid")
        if s_uuid is not None and o_uuid is not None:
            return s_uuid == o_uuid

        # Compare by ref identity
        if self._ref_type is not None and self._ref_type == other._ref_type:
            return self._ref_id == other._ref_id

        return self is other

    def __hash__(self) -> int:
        """Return the hash."""
        s_uuid = self.fields.get("uuid")
        if s_uuid is not None:
            return hash(s_uuid)

        return hash(self._handle) if self._handle is not None else id(self)

