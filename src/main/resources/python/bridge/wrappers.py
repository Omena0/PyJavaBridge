"""Proxy wrappers — all ProxyBase subclasses that mirror Bukkit/Paper objects."""
from __future__ import annotations

import asyncio
import atexit
import inspect
import ipaddress
import math
import threading
import sys
import uuid
from urllib.parse import urlsplit
from types import SimpleNamespace
from typing import Any, Callable, Dict, Generic, List, Literal, Optional, TypeVar, cast

from bridge.errors import BridgeError, ConnectionError, EntityGoneException
from bridge.utils import _extract_xyz
from bridge.types import *
from bridge.connection import BridgeConnection

# Injected by bridge.__init__ during _bootstrap()
_connection:BridgeConnection = None  # type: ignore[assignment]
_player_uuid_cache: Dict[str, str] = {}
_PLAYER_UUID_CACHE_MAX = 1000
_SHUTTING_DOWN = False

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

    def _call_ff(self, method: str, *args: Any, **kwargs: Any) -> BridgeCall:
        """Queue a fire-and-forget operation and return its queue-completion awaitable.

        Awaiting the result confirms that the call was queued to the bridge
        transport (or the active batch), not that the server-side operation finished.
        """
        if _connection is None:
            raise ConnectionError("Bridge not connected")

        if self._handle is None and self._target == "ref":
            if kwargs:
                return _connection.call_fire_forget(method="call", args=[self._ref_type, self._ref_id, method, list(args), kwargs], target="ref")
            return _connection.call_fire_forget(method="call", args=[self._ref_type, self._ref_id, method, list(args)], target="ref")

        return _connection.call_fire_forget(method=method, args=list(args), handle=self._handle, target=self._target, **kwargs)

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
        if name in self.fields:
            return self.fields[name]

        return BridgeMethod(self, name)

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
        if field in self.fields:
            return self.fields[field]

        return self._call(method)

    def _field_or_call_sync(self, field: str, method: str) -> Any:
        """Return a cached field value, or invoke the bridge method synchronously."""
        if field in self.fields:
            return self.fields[field]

        return self._call_sync(method)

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

        if self._handle is not None:
            return hash(self._handle)

        return id(self)

_EventPayloadT = TypeVar("_EventPayloadT")
_PDCValueT = TypeVar("_PDCValueT")

_EVENT_OPTIONAL_FIELDS = frozenset({
    "player",
    "block",
    "entity",
    "damager",
    "damage",
    "final_damage",
    "damage_cause",
    "item",
    "inventory",
    "chunk",
    "action",
    "hand",
    "from",
    "to",
    "cause",
    "velocity",
    "reason",
    "message",
    "new_slot",
    "previous_slot",
    "amount",
    "slot",
    "target",
})


class Event(ProxyBase, Generic[_EventPayloadT]):
    fields: _EventPayloadT
    """Base event proxy."""

    def __getattr__(self, name: str) -> Any:
        """Return None for known optional event fields that were not supplied."""
        if name in _EVENT_OPTIONAL_FIELDS:
            return self.fields.get(name)

        return super().__getattr__(name)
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

class WorldTime:
    """Represents a Minecraft world time of day (0-24000 ticks).

    Well-known times:
        WorldTime.DAWN      = 0
        WorldTime.NOON      = 6000
        WorldTime.DUSK      = 12000
        WorldTime.MIDNIGHT  = 18000
    """
    DAWN: WorldTime | None = None
    NOON: WorldTime | None = None
    DUSK: WorldTime | None = None
    MIDNIGHT: WorldTime | None = None

    def __init__(self, ticks: int) -> None:
        """Initialise a new WorldTime."""
        self.ticks = ticks % 24000

    @classmethod
    def from_hours(cls, hours: float) -> WorldTime:
        """Create a WorldTime from fractional hours (0.0–24.0)."""
        mc_hours = (hours - 6.0) % 24.0
        return cls(int(mc_hours * 1000))

    @property
    def hours(self) -> float:
        """The hours value."""
        return ((self.ticks / 1000.0) + 6.0) % 24.0

    @property
    def is_day(self) -> bool:
        """The is day value."""
        return 0 <= self.ticks < 12000

    @property
    def is_night(self) -> bool:
        """The is night value."""
        return self.ticks >= 12000

    def __eq__(self, other: object) -> bool:
        """Check equality."""
        if isinstance(other, WorldTime):
            return self.ticks == other.ticks

        if isinstance(other, int):
            return self.ticks == other % 24000

        return NotImplemented

    def __hash__(self) -> int:
        """Return the hash."""
        return hash(self.ticks)

    def __int__(self) -> int:
        """Return the integer value."""
        return self.ticks

    def __repr__(self) -> str:
        """Return a string representation."""
        h = self.hours
        hh = int(h)
        mm = int((h - hh) * 60)
        return f"WorldTime(ticks={self.ticks}, {hh:02d}:{mm:02d})"

WorldTime.DAWN     = WorldTime(0)
WorldTime.NOON     = WorldTime(6000)
WorldTime.DUSK     = WorldTime(12000)
WorldTime.MIDNIGHT = WorldTime(18000)

_at_time_handlers: Dict[str, List[tuple]] = {}
_at_time_loop_started = False
_at_time_loop_lock = threading.Lock()

def _start_at_time_loop() -> None:
    """Scheduler that runs callbacks when the world reaches a given time."""
    global _at_time_loop_started
    with _at_time_loop_lock:
        if _at_time_loop_started or _connection is None:
            return

        _at_time_loop_started = True

    async def _poll() -> None:
        """Poll the server time in a background loop."""
        prev_times: Dict[str, int] = {}
        while True:
            conn = _connection
            thread = getattr(conn, "_thread", None) if conn is not None else None
            if conn is None or thread is None or not thread.is_alive():
                break

            try:
                for world_name, entries in list(_at_time_handlers.items()):
                    if not entries:
                        continue

                    w = World(name=world_name)
                    current = int(await w._call("getTime"))
                    current_day = current % 24000
                    prev = prev_times.get(world_name)
                    if prev is not None:
                        prev_day = prev % 24000
                        for target_ticks, handler in entries:
                            if prev_day <= target_ticks < current_day or (
                                current_day < prev_day and (target_ticks >= prev_day or target_ticks < current_day)
                            ):
                                try:
                                    result = handler(w)
                                    if inspect.isawaitable(result):
                                        await result
                                except Exception as exc:
                                    _print(f"[PyJavaBridge] at_time handler error: {exc}")

                    prev_times[world_name] = current
            except Exception:
                pass

            await conn.wait(20)

    _connection.on("server_boot", lambda _: asyncio.ensure_future(_poll()))

class Plugin(ProxyBase):
    """Metadata and current enabled state for a server plugin."""
    @property
    def name(self) -> str:
        """The plugin's registered name."""
        return self.fields["name"]

    @property
    def version(self) -> str:
        """The plugin's declared version."""
        return self.fields["version"]

    @property
    def description(self) -> Optional[str]:
        """The plugin's description, or None when not declared."""
        return self.fields.get("description")

    @property
    def data_folder(self) -> str:
        """The plugin's absolute data-folder path."""
        return self.fields["data_folder"]

    @property
    def enabled(self) -> bool:
        """Whether the plugin is currently enabled."""
        return self._call_sync("isEnabled")


class PluginManager(ProxyBase):
    """Typed lookups for installed server plugins."""
    @property
    def plugins(self) -> list[Plugin]:
        """A snapshot of installed plugins."""
        return self._call_sync("getPlugins")

    def get_plugin(self, name: str) -> Optional[Plugin]:
        """Return the plugin with this exact name, or None if it is not installed."""
        return self._call_sync("getPlugin", name)

    def is_plugin_enabled(self, name: str) -> bool:
        """Return whether the named plugin is currently enabled."""
        return self._call_sync("isPluginEnabled", name)

    def _resolve_plugin(self, plugin: Plugin | str) -> Plugin:
        if isinstance(plugin, str):
            resolved = self.get_plugin(plugin)
            if resolved is None:
                raise ValueError(f"No plugin named {plugin!r} is installed")
            return resolved
        if not isinstance(plugin, Plugin):
            raise TypeError("plugin must be a Plugin instance or exact plugin name")
        return plugin

    def enable_plugin(self, plugin: Plugin | str) -> BridgeCall:
        """Enable an installed plugin and surface Paper errors when awaited."""
        return self._call("enablePlugin", self._resolve_plugin(plugin))

    def disable_plugin(self, plugin: Plugin | str) -> BridgeCall:
        """Disable an installed plugin and surface Paper errors when awaited."""
        return self._call("disablePlugin", self._resolve_plugin(plugin))


class Server(ProxyBase):
    """Server-level API."""
    def broadcast(self, message: str) -> BridgeCall:
        """Broadcast a message to all players. Fire-and-forget; awaiting confirms the call was queued."""
        return self._call_ff("broadcastMessage", message)

    def execute(self, command: str) -> BridgeCall:
        """Execute a server command. Fire-and-forget; awaiting confirms the call was queued."""
        return self._call_ff("execute", command)

    @property
    def players(self) -> list[Player]:
        """The players value."""
        return self._call_sync("getOnlinePlayers")

    @property
    def whitelist_enabled(self) -> bool:
        """Whether the server requires players to be whitelisted to join."""
        return self._call_sync("hasWhitelist")

    @property
    def whitelisted_players(self) -> list[OfflinePlayer]:
        """A fresh snapshot of accounts on the server whitelist."""
        return self._call_sync("getWhitelistedPlayers")

    def set_whitelist_enabled(self, enabled: bool) -> BridgeCall:
        """Enable or disable the server whitelist."""
        if not isinstance(enabled, bool):
            raise TypeError("enabled must be a bool")
        return self._call("setWhitelist", enabled)

    @staticmethod
    def _validate_ban_target(target: str, ban_type: Literal["PROFILE", "IP"]) -> str:
        if not isinstance(target, str) or not target.strip():
            raise ValueError("ban target must be a non-empty string")
        if ban_type == "PROFILE":
            try:
                return str(uuid.UUID(target))
            except ValueError as exc:
                raise ValueError("Profile ban target must be a UUID") from exc
        try:
            address = ipaddress.ip_address(target)
        except ValueError as exc:
            raise ValueError("IP ban target must be an IPv4 or IPv6 address") from exc
        if isinstance(address, ipaddress.IPv6Address) and address.scope_id is not None:
            raise ValueError("IP ban target must not include an IPv6 scope identifier")
        return str(address)

    @staticmethod
    def _validate_ban_type(ban_type: str) -> Literal["PROFILE", "IP"]:
        if not isinstance(ban_type, str):
            raise TypeError("ban_type must be 'PROFILE' or 'IP'")
        normalized = ban_type.upper()
        if normalized not in ("PROFILE", "IP"):
            raise ValueError("ban_type must be 'PROFILE' or 'IP'")
        return cast(Literal["PROFILE", "IP"], normalized)

    def get_ban_entry(self, target: str, ban_type: Literal["PROFILE", "IP"] = "PROFILE") -> BanEntry | None:
        """Return a snapshot of the matching ban entry, if one exists."""
        normalized_type = self._validate_ban_type(ban_type)
        return self._call_sync("getBanEntry", self._validate_ban_target(target, normalized_type), normalized_type)

    def ban_entries(self, ban_type: Literal["PROFILE", "IP"] = "PROFILE") -> list[BanEntry]:
        """Return a fresh snapshot of entries in one ban list."""
        return self._call_sync("getBanEntries", self._validate_ban_type(ban_type))

    def is_banned(self, target: str, ban_type: Literal["PROFILE", "IP"] = "PROFILE") -> bool:
        """Check whether a target is present in one ban list."""
        normalized_type = self._validate_ban_type(ban_type)
        return self._call_sync("isBanned", self._validate_ban_target(target, normalized_type), normalized_type)

    def ban(
        self,
        target: str,
        reason: str = "",
        expires_at: int | None = None,
        source: str = "",
        ban_type: Literal["PROFILE", "IP"] = "PROFILE",
    ) -> BridgeCall:
        """Add a profile or IP ban; ``expires_at`` is a Unix timestamp in milliseconds."""
        if not isinstance(reason, str):
            raise TypeError("reason must be a string")
        if expires_at is not None and type(expires_at) is not int:
            raise TypeError("expires_at must be an integer Unix timestamp in milliseconds or None")
        if not isinstance(source, str):
            raise TypeError("source must be a string")
        normalized_type = self._validate_ban_type(ban_type)
        return self._call(
            "addBan",
            self._validate_ban_target(target, normalized_type),
            reason,
            expires_at,
            source,
            normalized_type,
        )

    def pardon(self, target: str, ban_type: Literal["PROFILE", "IP"] = "PROFILE") -> BridgeCall:
        """Remove a profile or IP ban."""
        normalized_type = self._validate_ban_type(ban_type)
        return self._call("pardon", self._validate_ban_target(target, normalized_type), normalized_type)

    def get_player(self, name: str) -> Player | None:
        """Return the online player with this exact name, or ``None`` when no such player is online."""
        for player in self.players or []:
            if getattr(player, "name", None) == name:
                return player
        return None

    def create_profile(self, uuid: str | None = None, name: str | None = None) -> BridgeCall:
        """Create a player profile from a UUID, name, or both."""
        if uuid is None and name is None:
            raise ValueError("create_profile requires a UUID or name")
        uuid_value = None
        if uuid is not None:
            import uuid as uuid_mod

            try:
                uuid_value = uuid_mod.UUID(str(uuid))
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Invalid player profile UUID: {uuid!r}") from exc
        if name is not None and not name:
            raise ValueError("Player profile name cannot be empty")
        if uuid_value is not None and name is not None:
            return self._call("createProfile", uuid_value, name)
        return self._call("createProfile", uuid_value if uuid_value is not None else name)

    @property
    def worlds(self) -> list[World]:
        """The worlds value."""
        return self._call_sync("getWorlds")

    def world(self, name: str) -> BridgeCall:
        """Get a world by name."""
        return self._call("getWorld", name)

    @property
    def scoreboard_manager(self) -> Any:
        """The scoreboard manager value."""
        return self._call_sync("getScoreboardManager")

    def create_boss_bar(self, title: str, color: BarColor, style: BarStyle) -> Any:
        """Create a new boss bar."""
        return self._call("createBossBar", title, color, style)

    @property
    def boss_bars(self) -> Any:
        """The boss bars value."""
        return self._call_sync("getBossBars")

    def get_advancement(self, key: str) -> Any:
        """Get an advancement by its key."""
        return self._call("getAdvancement", key)

    @property
    def plugin_manager(self) -> PluginManager:
        """The server's typed plugin manager."""
        return self._call_sync("getPluginManager")

    @property
    def scheduler(self) -> Any:
        """The scheduler value."""
        return self._call_sync("getScheduler")

    @async_task
    async def after(self, ticks: int = 1, after: Optional[Callable[[], Any]] = None) -> Any:
        """Wait for the given number of server ticks."""
        await _connection.wait(ticks)
        if after is not None:
            result = after()
            if hasattr(result, "__await__"):
                await result

        return None

    def frame(self) -> Any:
        """Enter batching mode for multiple calls."""
        return _connection.frame()

    def atomic(self) -> Any:
        """Enter atomic mode and yield an int-like aborted-call counter."""
        return _connection.atomic()

    @async_task
    async def flush(self) -> Any:
        """Flush all pending batched calls and return aborted-call count."""
        return await _connection.flush()

    @property
    def tps(self) -> Any:
        """The tps value."""
        return _connection.call_sync(method="tps", target="metrics")

    @property
    def mspt(self) -> Any:
        """The mspt value."""
        return _connection.call_sync(method="mspt", target="metrics")

    @property
    def last_tick_time(self) -> Any:
        """The last tick time value."""
        return _connection.call_sync(method="lastTickTime", target="metrics")

    @property
    def queue_len(self) -> Any:
        """The queue len value."""
        return _connection.call_sync(method="queueLen", target="metrics")

    @property
    def name(self) -> Any:
        """The name value."""
        return self.fields.get("name") or self._call_sync("getName")

    @property
    def version(self) -> Any:
        """The version value."""
        return self.fields.get("version") or self._call_sync("getVersion")

    @property
    def motd(self) -> Any:
        """The motd value."""
        return self._call_sync("getMotd")

    @property
    def max_players(self) -> Any:
        """The max players value."""
        return self._call_sync("getMaxPlayers")

    # StructureManager
    def save_structure(
            self, name: str, world: Any, x1: int, y1: int, z1: int,
            x2: int, y2: int, z2: int,
    ) -> Any:
        """Save a region as a named structure."""
        world_name = world.name if hasattr(world, "name") else str(world)
        return self._call("saveStructure", name, world_name, x1, y1, z1, x2, y2, z2)

    def load_structure(
            self, name: str, world: Any, x: float, y: float, z: float,
            include_entities: bool = False,
    ) -> Any:
        """Place a saved structure at a location."""
        world_name = world.name if hasattr(world, "name") else str(world)
        return self._call("loadStructure", name, world_name, x, y, z, include_entities)

    def delete_structure(self, name: str) -> Any:
        """Delete a saved structure."""
        return self._call("deleteStructure", name)

    @property
    def structures(self) -> Any:
        """List all saved structure names."""
        return self._call_sync("listStructures")

    # WorldCreator
    def create_world(
            self, name: str, *, environment: str = "NORMAL",
            world_type: str = "NORMAL", seed: Optional[int] = None,
            generate_structures: bool = True,
    ) -> Any:
        """Create or load a world."""
        opts = {"name": name, "environment": environment, "type": world_type,
                "generate_structures": generate_structures}

        if seed is not None:
            opts["seed"] = seed

        return self._call("createWorld", opts)

    def unload_world(self, name: str) -> Any:
        """Unload (delete from memory) a world."""
        return self._call("deleteWorld", name)

# Per-entity tags keyed by UUID, shared across all instances of the same entity.
_entity_tags: Dict[str, set] = {}

# Transient per-entity metadata keyed by UUID (Python-side only, not persisted).
_entity_metadata: Dict[str, Dict[str, Any]] = {}

class Entity(ProxyBase):
    """Base entity proxy."""
    @classmethod
    def spawn(cls, entity_type: EntityType | str, location: Location, **kwargs: Any) -> Any:
        """Spawn the entity."""
        world = location.world
        if isinstance(world, str):
            world = World(name=world)

        if world is None:
            raise BridgeError("Location must have a world to spawn an entity")

        return world.spawn_entity(location, entity_type, **kwargs)

    def __init__(self, handle: Optional[int] = None, type_name: Optional[str] = None, fields: Optional[Dict[str, Any]] = None, target: Optional[str] = None, uuid: Optional[str] = None, ref_type: Optional[str] = None, ref_id: Optional[str] = None) -> None:
        """Initialise a new Entity."""
        if handle is None and uuid is not None:
            super().__init__(handle=None, type_name=type_name, fields=fields, target="ref", ref_type="entity", ref_id=str(uuid))
            self.fields.setdefault("uuid", str(uuid))
            return

        if handle is None and ref_type is not None and ref_id is not None:
            super().__init__(handle=None, type_name=type_name, fields=fields, target="ref", ref_type=ref_type, ref_id=ref_id)
            return

        super().__init__(handle=handle, type_name=type_name, fields=fields, target=target)

    def __bool__(self) -> bool:
        """Return a boolean value."""
        try:
            return self._call_sync("isValid")
        except EntityGoneException:
            return False

    def teleport(self, location: Location) -> BridgeCall:
        """Teleport to a location."""
        self._invalidate_field("location", "world")
        return self._call_ff("teleport", location)

    def remove(self) -> BridgeCall:
        """Remove this object."""
        return self._call_ff("remove")

    def get_persistent_data_value(self, key: NamespacedKey | str, value_type: PDCType[_PDCValueT]) -> _PDCValueT | None:
        """Get a typed persistent data value from this entity."""
        if not isinstance(value_type, PDCType):
            raise TypeError("value_type must be a PDCType")
        return self._call_sync("getEntityPDCValue", key, value_type.name)

    def set_persistent_data_value(self, key: NamespacedKey | str, value_type: PDCType[_PDCValueT], value: _PDCValueT) -> BridgeCall:
        """Set a typed persistent data value on this entity."""
        if not isinstance(value_type, PDCType):
            raise TypeError("value_type must be a PDCType")
        return self._call("setEntityPDCValue", key, value_type.name, value)

    def has_persistent_data_value(self, key: NamespacedKey | str, value_type: PDCType[Any]) -> bool:
        """Return whether this entity has a typed persistent data value."""
        if not isinstance(value_type, PDCType):
            raise TypeError("value_type must be a PDCType")
        return self._call_sync("hasEntityPDCValue", key, value_type.name)

    @property
    def velocity(self) -> Any:
        """The velocity value."""
        return self._call_sync("getVelocity")

    @velocity.setter
    def velocity(self, vector: Vector) -> None:
        """Set the velocity value."""
        self._call_sync("setVelocity", vector)

    @property
    def is_dead(self) -> Any:
        """The is dead value."""
        return self._call_sync("isDead")

    @property
    def is_alive(self) -> Any:
        """The is alive value."""
        return not self.is_dead

    @property
    def is_valid(self) -> Any:
        """The is valid value."""
        return self._call_sync("isValid")

    @property
    def is_on_ground(self) -> bool:
        """Whether the entity is currently on the ground."""
        return self._call_sync("isOnGround")

    @property
    def is_silent(self) -> bool:
        """Whether the entity's sounds are suppressed."""
        return self._call_sync("isSilent")

    def set_silent(self, value: bool) -> BridgeCall:
        """Set whether the entity's sounds are suppressed."""
        return self._call("setSilent", value)

    @property
    def is_glowing(self) -> bool:
        """Whether the entity has the glowing outline effect."""
        return self._call_sync("isGlowing")

    def set_glowing(self, value: bool) -> BridgeCall:
        """Set whether the entity has the glowing outline effect."""
        return self._call("setGlowing", value)

    @property
    def is_invulnerable(self) -> bool:
        """Whether the entity is invulnerable to damage."""
        return self._call_sync("isInvulnerable")

    def set_invulnerable(self, value: bool) -> BridgeCall:
        """Set whether the entity is invulnerable to damage."""
        return self._call("setInvulnerable", value)

    @property
    def fall_distance(self) -> float:
        """The entity's current fall distance."""
        return self._call_sync("getFallDistance")

    def set_fall_distance(self, distance: float) -> BridgeCall:
        """Set the entity's fall distance."""
        return self._call("setFallDistance", distance)

    @property
    def fire_ticks(self) -> Any:
        """The fire ticks value."""
        return self._call_sync("getFireTicks")

    @fire_ticks.setter
    def fire_ticks(self, ticks: int) -> None:
        """Set the fire ticks value."""
        self._call_sync("setFireTicks", ticks)

    def add_passenger(self, entity: Entity) -> BridgeCall:
        """Add a passenger."""
        return self._call("addPassenger", entity)

    def remove_passenger(self, entity: Entity) -> BridgeCall:
        """Remove a passenger."""
        return self._call("removePassenger", entity)

    @property
    def passengers(self) -> Any:
        """The passengers value."""
        return self._call_sync("getPassengers")

    @property
    def custom_name(self) -> Any:
        """The custom name value."""
        return self._call_sync("getCustomName")

    @custom_name.setter
    def custom_name(self, name: str) -> None:
        """Set the custom name value."""
        self._call_sync("setCustomName", name)

    @custom_name.deleter
    def custom_name(self) -> None:
        """Return the custom display name."""
        self._call_sync("setCustomName", None)

    @property
    def custom_name_visible(self) -> bool:
        """The custom name visible value."""
        return self._call_sync("isCustomNameVisible")

    @custom_name_visible.setter
    def custom_name_visible(self, value: bool) -> None:
        """Set the custom name visible value."""
        self._call_sync("setCustomNameVisible", value)

    @property
    def uuid(self) -> Any:
        """The uuid value."""
        return self._field_or_call_sync("uuid", "getUniqueId")

    @property
    def type(self) -> EntityType:
        """The type value."""
        return self._field_or_call_sync("type", "getType")

    @property
    def is_projectile(self) -> Any:
        """The is projectile value."""
        return self.fields.get("is_projectile", False)

    @property
    def shooter(self) -> Any:
        """The shooter value."""
        return self._field_or_call_sync("shooter", "getShooter")

    @property
    def is_tamed(self) -> Any:
        """The is tamed value."""
        return self.fields.get("is_tamed", False)

    @property
    def owner(self) -> Any:
        """The owner value."""
        return self._field_or_call_sync("owner", "getOwner")

    @property
    def owner_uuid(self) -> Any:
        """The owner uuid value."""
        return self.fields.get("owner_uuid")

    @property
    def owner_name(self) -> Any:
        """The owner name value."""
        return self.fields.get("owner_name")

    @property
    def source(self) -> Any:
        """The source value."""
        return self._field_or_call_sync("source", "getSource")

    @property
    def location(self) -> Any:
        """The location value."""
        return self._call_sync("getLocation")

    @property
    def yaw(self) -> float:
        """The yaw value."""
        loc = self._call_sync("getLocation")
        return float(loc.yaw) if loc else 0.0

    @property
    def pitch(self) -> float:
        """The pitch value."""
        loc = self._call_sync("getLocation")
        return float(loc.pitch) if loc else 0.0

    @property
    def look_direction(self) -> Vector:
        """Normalized direction vector from the entity's yaw and pitch."""
        loc = self._call_sync("getLocation")
        yaw = math.radians(float(loc.yaw)) if loc else 0.0
        pitch = math.radians(float(loc.pitch)) if loc else 0.0
        x = -math.sin(yaw) * math.cos(pitch)
        y = -math.sin(pitch)
        z = math.cos(yaw) * math.cos(pitch)
        return Vector(x=x, y=y, z=z)

    @property
    def world(self) -> Any:
        """The world value."""
        return self._call_sync("getWorld")

    @property
    def equipment(self) -> Any:
        """The entity's equipment (armor, held items)."""
        return self._call_sync("getEquipment")

    @property
    def inventory(self) -> Any:
        """Entity inventory — returns equipment for mobs, inventory for players."""
        return self._call_sync("getEquipment")

    @property
    def held_item(self) -> Any:
        """The item in the entity's main hand (equipment slot)."""
        equipment = self.equipment
        if equipment is None:
            return None

        return equipment._call_sync("getItemInMainHand")

    @property
    def target(self) -> Any:
        """The target value."""
        return self._call_sync("getTarget")

    @target.setter
    def target(self, entity: Entity | None = None) -> None:
        """Set the target value."""
        self._call_sync("setTarget", entity)

    @target.deleter
    def target(self) -> None:
        """Return the current target entity."""
        self._call_sync("setTarget", None)

    @property
    def is_aware(self) -> Any:
        """The is aware value."""
        return self._call_sync("isAware")

    @is_aware.setter
    def is_aware(self, aware: bool) -> None:
        """Set the is aware value."""
        self._call_sync("setAware", aware)

    def pathfind_to(self, location: Location, speed: float = 1.0) -> Any:
        """Start pathfinding to a location."""
        return self._call_sync("pathfindTo", location, speed)

    def stop_pathfinding(self) -> BridgeCall:
        """Stop the current pathfinding."""
        return self._call_ff("stopPathfinding")

    def has_line_of_sight(self, entity: Entity) -> Any:
        """Check if line of sight exists."""
        return self._call_sync("hasLineOfSight", entity)

    def look_at(self, location: Location) -> Any:
        """Make the entity look at a location."""
        return self._call("lookAt", location)

    # AI Goals (Paper MobGoals API)
    @property
    def goal_types(self) -> list:
        """List all active AI goal type keys on this mob."""
        return self._call_sync("getGoalTypes")

    def remove_goal(self, goal_key: str) -> bool:
        """Remove an AI goal by its key."""
        return self._call_sync("removeGoal", goal_key)

    def remove_all_goals(self) -> BridgeCall:
        """Remove all AI goals from this mob."""
        return self._call_ff("removeAllGoals")

    def damage(self, amount: float) -> BridgeCall:
        """Apply damage to the entity."""
        return self._call_ff("damage", amount)

    def add_tag(self, tag: str) -> None:
        """Add a tag to this entity (shared across all instances with the same UUID)."""
        _entity_tags.setdefault(self.uuid, set()).add(tag)

    def remove_tag(self, tag: str) -> None:
        """Remove a tag from this entity."""
        tags = _entity_tags.get(self.uuid)
        if tags:
            tags.discard(tag)

    @property
    def tags(self) -> set:
        """All tags on this entity."""
        return set(_entity_tags.get(self.uuid, set()))

    def is_tagged(self, tag: str) -> bool:
        """Check if this entity has a tag."""
        tags = _entity_tags.get(self.uuid)
        return tag in tags if tags else False

    @property
    def gravity(self) -> bool:
        """The gravity value."""
        return self._call_sync("hasGravity")

    @gravity.setter
    def gravity(self, value: bool) -> None:
        """Set the gravity value."""
        self._call_sync("setGravity", value)

    @property
    def glowing(self) -> bool:
        """The glowing value."""
        return self._call_sync("isGlowing")

    @glowing.setter
    def glowing(self, value: bool) -> None:
        """Set the glowing value."""
        self._call_sync("setGlowing", value)

    @property
    def invisible(self) -> bool:
        """The invisible value."""
        return self._call_sync("isInvisible")

    @invisible.setter
    def invisible(self, value: bool) -> None:
        """Set the invisible value."""
        self._call_sync("setInvisible", value)

    @property
    def invulnerable(self) -> bool:
        """The invulnerable value."""
        return self._call_sync("isInvulnerable")

    @invulnerable.setter
    def invulnerable(self, value: bool) -> None:
        """Set the invulnerable value."""
        self._call_sync("setInvulnerable", value)

    @property
    def silent(self) -> bool:
        """The silent value."""
        return self._call_sync("isSilent")

    @silent.setter
    def silent(self, value: bool) -> None:
        """Set the silent value."""
        self._call_sync("setSilent", value)

    @property
    def persistent(self) -> bool:
        """The persistent value."""
        return self._call_sync("isPersistent")

    @persistent.setter
    def persistent(self, value: bool) -> None:
        """Set the persistent value."""
        self._call_sync("setPersistent", value)

    @property
    def collidable(self) -> bool:
        """The collidable value."""
        return self._call_sync("isCollidable")

    @collidable.setter
    def collidable(self, value: bool) -> None:
        """Set the collidable value."""
        self._call_sync("setCollidable", value)

    @property
    def portal_cooldown(self) -> int:
        """The portal cooldown value."""
        return self._call_sync("getPortalCooldown")

    @portal_cooldown.setter
    def portal_cooldown(self, ticks: int) -> None:
        """Set the portal cooldown value."""
        self._call_sync("setPortalCooldown", ticks)

    @property
    def max_fire_ticks(self) -> int:
        """The max fire ticks value."""
        return self._call_sync("getMaxFireTicks")

    @property
    def freeze_ticks(self) -> int:
        """The freeze ticks value."""
        return self._call_sync("getFreezeTicks")

    @freeze_ticks.setter
    def freeze_ticks(self, ticks: int) -> None:
        """Set the freeze ticks value."""
        self._call_sync("setFreezeTicks", ticks)

    @property
    def height(self) -> float:
        """The height value."""
        return self._call_sync("getHeight")

    @property
    def width(self) -> float:
        """The width value."""
        return self._call_sync("getWidth")

    @property
    def bounding_box(self) -> dict[str, float]:
        """The bounding box value."""
        return self._call_sync("getBoundingBox")

    @property
    def metadata(self) -> dict:
        """Transient per-entity key/value storage (Python-side only, not persisted)."""
        uid = self.uuid
        if uid not in _entity_metadata:
            _entity_metadata[uid] = {}

        return _entity_metadata[uid]

# ── Entity Subtypes ──────────────────────────────────────────────────
class ArmorStand(Entity):
    """ArmorStand entity with pose and equipment properties."""

    @property
    def small(self) -> bool:
        """The small value."""
        return self._call_sync("isSmall")

    @small.setter
    def small(self, value: bool) -> None:
        """Set the small value."""
        self._call_sync("setSmall", value)

    @property
    def visible(self) -> bool:
        """The visible value."""
        return not self._call_sync("isInvisible")

    @visible.setter
    def visible(self, value: bool) -> None:
        """Set the visible value."""
        self._call_sync("setInvisible", not value)

    @property
    def arms(self) -> bool:
        """The arms value."""
        return self._call_sync("hasArms")

    @arms.setter
    def arms(self, value: bool) -> None:
        """Set the arms value."""
        self._call_sync("setArms", value)

    @property
    def base_plate(self) -> bool:
        """The base plate value."""
        return self._call_sync("hasBasePlate")

    @base_plate.setter
    def base_plate(self, value: bool) -> None:
        """Set the base plate value."""
        self._call_sync("setBasePlate", value)

    @property
    def marker(self) -> bool:
        """The marker value."""
        return self._call_sync("isMarker")

    @marker.setter
    def marker(self, value: bool) -> None:
        """Set the marker value."""
        self._call_sync("setMarker", value)

    @property
    def head_pose(self) -> Any:
        """The head pose value."""
        return self._call_sync("getHeadPose")

    @head_pose.setter
    def head_pose(self, pose: Any) -> None:
        """Set the head pose value."""
        self._call_sync("setHeadPose", pose)

    @property
    def body_pose(self) -> Any:
        """The body pose value."""
        return self._call_sync("getBodyPose")

    @body_pose.setter
    def body_pose(self, pose: Any) -> None:
        """Set the body pose value."""
        self._call_sync("setBodyPose", pose)

    @property
    def left_arm_pose(self) -> Any:
        """The left arm pose value."""
        return self._call_sync("getLeftArmPose")

    @left_arm_pose.setter
    def left_arm_pose(self, pose: Any) -> None:
        """Set the left arm pose value."""
        self._call_sync("setLeftArmPose", pose)

    @property
    def right_arm_pose(self) -> Any:
        """The right arm pose value."""
        return self._call_sync("getRightArmPose")

    @right_arm_pose.setter
    def right_arm_pose(self, pose: Any) -> None:
        """Set the right arm pose value."""
        self._call_sync("setRightArmPose", pose)

    @property
    def left_leg_pose(self) -> Any:
        """The left leg pose value."""
        return self._call_sync("getLeftLegPose")

    @left_leg_pose.setter
    def left_leg_pose(self, pose: Any) -> None:
        """Set the left leg pose value."""
        self._call_sync("setLeftLegPose", pose)

    @property
    def right_leg_pose(self) -> Any:
        """The right leg pose value."""
        return self._call_sync("getRightLegPose")

    @right_leg_pose.setter
    def right_leg_pose(self, pose: Any) -> None:
        """Set the right leg pose value."""
        self._call_sync("setRightLegPose", pose)

class Villager(Entity):
    """Villager entity with profession and trade properties."""

    @property
    def profession(self) -> str:
        """The profession value."""
        return self._call_sync("getProfession")

    @profession.setter
    def profession(self, value: str) -> None:
        """Set the profession value."""
        self._call_sync("setProfession", value)

    @property
    def villager_type(self) -> str:
        """The villager type value."""
        return self._call_sync("getVillagerType")

    @villager_type.setter
    def villager_type(self, value: str) -> None:
        """Set the villager type value."""
        self._call_sync("setVillagerType", value)

    @property
    def villager_level(self) -> int:
        """The villager level value."""
        return self._call_sync("getVillagerLevel")

    @villager_level.setter
    def villager_level(self, value: int) -> None:
        """Set the villager level value."""
        self._call_sync("setVillagerLevel", value)

    @property
    def villager_experience(self) -> int:
        """The villager experience value."""
        return self._call_sync("getVillagerExperience")

    @villager_experience.setter
    def villager_experience(self, value: int) -> None:
        """Set the villager experience value."""
        self._call_sync("setVillagerExperience", value)

    @property
    def recipes(self) -> list[MerchantRecipeData]:
        """Get the villager's trade recipes."""
        return self._call_sync("getRecipes")

    @recipes.setter
    def recipes(self, value: list[MerchantRecipeData]) -> None:
        """Set the villager's trade recipes."""
        self._call_sync("setRecipes", value)

    @property
    def recipe_count(self) -> int:
        """Get the number of trade recipes."""
        return self._call_sync("getRecipeCount")

    def add_recipe(
            self, result: dict[str, Any], ingredients: list[dict[str, Any]], max_uses: int = 1,
            experience_reward: bool = True, villager_experience: int = 0,
            price_multiplier: float = 0.0, demand: int = 0, special_price: int = 0,
    ) -> None:
        """Add a trade recipe to this villager.

        Args:
            result: Serialized ItemStack dict for the result item.
            ingredients: List of serialized ItemStack dicts (1-2 items).
            max_uses: Maximum number of uses before the trade locks.
            experience_reward: Whether the trade rewards experience.
            villager_experience: Experience given to the villager.
            price_multiplier: Price multiplier based on demand.
            demand: Current demand for this trade.
            special_price: Special price adjustment.
        """
        self._call("addRecipe", {
            "result": result,
            "ingredients": ingredients,
            "maxUses": max_uses,
            "experienceReward": experience_reward,
            "villagerExperience": villager_experience,
            "priceMultiplier": price_multiplier,
            "demand": demand,
            "specialPrice": special_price,
        })

    def clear_recipes(self) -> None:
        """Remove all trade recipes from this villager."""
        self._call("clearRecipes")

class ItemFrame(Entity):
    """ItemFrame entity."""

    @property
    def item(self) -> Any:
        """The item value."""
        return self._call_sync("getItem")

    @item.setter
    def item(self, value: Any) -> None:
        """Set the item value."""
        self._call_sync("setItem", value)

    @item.deleter
    def item(self) -> None:
        """Return the item at the given slot."""
        self._call("setItem", None)

    @property
    def rotation(self) -> Any:
        """The rotation value."""
        return self._call_sync("getRotation")

    @rotation.setter
    def rotation(self, value: Any) -> None:
        """Set the rotation value."""
        self._call_sync("setRotation", value)

    @property
    def fixed(self) -> bool:
        """The fixed value."""
        return self._call_sync("isFixed")

    @fixed.setter
    def fixed(self, value: bool) -> None:
        """Set the fixed value."""
        self._call_sync("setFixed", value)

    @property
    def item_drop_chance(self) -> float:
        """The item drop chance value."""
        return self._call_sync("getItemDropChance")

    @item_drop_chance.setter
    def item_drop_chance(self, value: float) -> None:
        """Set the item drop chance value."""
        self._call_sync("setItemDropChance", value)

class FallingBlock(Entity):
    """FallingBlock entity."""

    @property
    def material(self) -> Any:
        """The material value."""
        return self._call_sync("getBlockData")

    @property
    def drop_item(self) -> bool:
        """The drop item value."""
        return self._call_sync("getDropItem")

    @drop_item.setter
    def drop_item(self, value: bool) -> None:
        """Set the drop item value."""
        self._call_sync("setDropItem", value)

    @property
    def can_hurt_entities(self) -> bool:
        """The can hurt entities value."""
        return self._call_sync("canHurtEntities")

    @can_hurt_entities.setter
    def can_hurt_entities(self, value: bool) -> None:
        """Set the can hurt entities value."""
        self._call_sync("setHurtEntities", value)

    @property
    def damage_per_block(self) -> float:
        """The damage per block value."""
        return self._call_sync("getDamagePerBlock")

    @damage_per_block.setter
    def damage_per_block(self, value: float) -> None:
        """Set the damage per block value."""
        self._call_sync("setDamagePerBlock", value)

    @property
    def max_damage(self) -> int:
        """The max damage value."""
        return self._call_sync("getMaxDamage")

    @max_damage.setter
    def max_damage(self, value: int) -> None:
        """Set the max damage value."""
        self._call_sync("setMaxDamage", value)

class AreaEffectCloud(Entity):
    """AreaEffectCloud entity with radius and effect properties."""

    @property
    def radius(self) -> float:
        """The radius value."""
        return self._call_sync("getRadius")

    @radius.setter
    def radius(self, value: float) -> None:
        """Set the radius value."""
        self._call_sync("setRadius", value)

    @property
    def color(self) -> Any:
        """The color value."""
        return self._call_sync("getColor")

    @color.setter
    def color(self, value: Any) -> None:
        """Set the color value."""
        self._call_sync("setColor", value)

    @property
    def duration(self) -> int:
        """The duration value."""
        return self._call_sync("getDuration")

    @duration.setter
    def duration(self, ticks: int) -> None:
        """Set the duration value."""
        self._call_sync("setDuration", ticks)

    @property
    def wait_time(self) -> int:
        """The wait time value."""
        return self._call_sync("getWaitTime")

    @wait_time.setter
    def wait_time(self, ticks: int) -> None:
        """Set the wait time value."""
        self._call_sync("setWaitTime", ticks)

    @property
    def radius_on_use(self) -> float:
        """The radius on use value."""
        return self._call_sync("getRadiusOnUse")

    @radius_on_use.setter
    def radius_on_use(self, value: float) -> None:
        """Set the radius on use value."""
        self._call_sync("setRadiusOnUse", value)

    @property
    def radius_per_tick(self) -> float:
        """The radius per tick value."""
        return self._call_sync("getRadiusPerTick")

    @radius_per_tick.setter
    def radius_per_tick(self, value: float) -> None:
        """Set the radius per tick value."""
        self._call_sync("setRadiusPerTick", value)

    @property
    def particle(self) -> Any:
        """The particle value."""
        return self._call_sync("getParticle")

    @particle.setter
    def particle(self, value: Any) -> None:
        """Set the particle value."""
        self._call_sync("setParticle", value)

class PlayerProfile(ProxyBase):
    """Mutable identity, properties, and completeness information for a player profile."""

    @property
    def name(self) -> Optional[str]:
        """The profile name, if available."""
        return self._call_sync("getName")

    @property
    def uuid(self) -> Optional[str]:
        """The profile UUID."""
        value = self._call_sync("getUniqueId")
        return str(value) if value is not None else None

    @property
    def is_complete(self) -> bool:
        """Whether the profile has the required identity and texture data."""
        return self._call_sync("isComplete")

    @property
    def skin_url(self) -> Optional[str]:
        """The skin texture URL, if set."""
        return self._call_sync("getSkinUrl")

    @property
    def cape_url(self) -> Optional[str]:
        """The cape texture URL, if set."""
        return self._call_sync("getCapeUrl")

    @property
    def skin_model(self) -> Optional[str]:
        """The skin model, either ``CLASSIC`` or ``SLIM``."""
        return self._call_sync("getSkinModel")

    @property
    def textures_are_signed(self) -> bool:
        """Whether the texture properties are signed."""
        return self._call_sync("isTextureSigned")

    @property
    def texture_timestamp(self) -> int:
        """The texture timestamp in milliseconds."""
        return self._call_sync("getTextureTimestamp")

    @property
    def textures_are_empty(self) -> bool:
        """Whether the profile has no skin or cape textures."""
        return self._call_sync("areTexturesEmpty")

    @staticmethod
    def _validate_texture_url(url: str) -> str:
        if not isinstance(url, str):
            raise TypeError("texture URL must be a string")
        parsed = urlsplit(url)
        if parsed.scheme.lower() not in ("http", "https") or not parsed.hostname:
            raise ValueError("texture URL must use HTTP or HTTPS and include a host")
        return url

    def set_skin(self, url: str, model: str = "CLASSIC") -> BridgeCall:
        """Set the skin URL and model."""
        texture_url = self._validate_texture_url(url)
        if not isinstance(model, str):
            raise TypeError("skin model must be a string")
        normalized_model = model.upper()
        if normalized_model not in ("CLASSIC", "SLIM"):
            raise ValueError("skin model must be 'CLASSIC' or 'SLIM'")
        return self._call("setSkin", texture_url, normalized_model)

    def set_cape(self, url: str) -> BridgeCall:
        """Set the cape URL."""
        return self._call("setCape", self._validate_texture_url(url))

    def clear_textures(self) -> BridgeCall:
        """Clear skin and cape textures from the profile."""
        return self._call("clearTextures")

    def set_name(self, name: str) -> BridgeCall:
        """Set the profile name."""
        if not name:
            raise ValueError("Player profile name cannot be empty")
        return self._call("setName", name)

    def set_uuid(self, uuid: str) -> BridgeCall:
        """Set the profile UUID."""
        import uuid as uuid_mod

        try:
            uuid_value = uuid_mod.UUID(str(uuid))
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Invalid player profile UUID: {uuid!r}") from exc
        return self._call("setId", uuid_value)

    @property
    def properties(self) -> list[ProfileProperty]:
        """The profile's properties."""
        return self._call_sync("getProperties")

    def has_property(self, name: str) -> bool:
        """Check whether the profile has a property with this name."""
        return self._call_sync("hasProperty", name)

    def set_property(self, property: ProfileProperty) -> BridgeCall:
        """Set a profile property."""
        if not isinstance(property, ProfileProperty):
            raise TypeError("property must be a ProfileProperty")
        return self._call_ff("setProperty", property)

    def remove_property(self, name: str) -> BridgeCall:
        """Remove a profile property by name."""
        return self._call("removeProperty", name)

    def clear_properties(self) -> BridgeCall:
        """Remove all profile properties."""
        return self._call_ff("clearProperties")


class OfflinePlayer(ProxyBase):
    """Offline-capable player identity and account state."""

    def __init__(
        self,
        handle: Optional[int] = None,
        type_name: Optional[str] = None,
        fields: Optional[Dict[str, Any]] = None,
        target: Optional[str] = None,
        uuid: Optional[str] = None,
        name: Optional[str] = None,
    ) -> None:
        if (
            isinstance(handle, str)
            and uuid is None
            and name is None
            and type_name is None
            and fields is None
            and target is None
        ):
            try:
                import uuid as uuid_mod
                uuid = str(uuid_mod.UUID(handle))
            except ValueError:
                name = handle
            handle = None

        if handle is None and uuid is None and name is None:
            raise ValueError("OfflinePlayer requires either uuid or name")
        if uuid is not None and name is not None:
            raise ValueError("Provide either uuid or name, not both")

        if handle is None and uuid is not None:
            import uuid as uuid_mod

            try:
                resolved_uuid = str(uuid_mod.UUID(str(uuid)))
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Invalid offline player UUID: {uuid!r}") from exc
            super().__init__(
                handle=None,
                type_name=type_name,
                fields=fields,
                target="ref",
                ref_type="offline_player_uuid",
                ref_id=resolved_uuid,
            )
        elif handle is None and name is not None:
            if not name:
                raise ValueError("OfflinePlayer name cannot be empty")
            super().__init__(
                handle=None,
                type_name=type_name,
                fields=fields,
                target="ref",
                ref_type="offline_player_name",
                ref_id=str(name),
            )
        else:
            super().__init__(handle=handle, type_name=type_name, fields=fields, target=target)

    @property
    def name(self) -> Optional[str]:
        """The known player name, or None if the server has no name for this account."""
        return self._call_sync("getName")

    @property
    def uuid(self) -> str:
        """The player's UUID."""
        return str(self._call_sync("getUniqueId"))

    @property
    def is_online(self) -> bool:
        """Whether the player is currently online."""
        return self._call_sync("isOnline")

    @property
    def has_played_before(self) -> bool:
        """Whether the player has previously joined this server."""
        return self._call_sync("hasPlayedBefore")

    @property
    def first_played(self) -> int:
        """The first-played time in Unix milliseconds, or 0 if unknown."""
        return self._call_sync("getFirstPlayed")

    @property
    def last_played(self) -> int:
        """The last-played time in Unix milliseconds, or 0 if unknown."""
        return self._call_sync("getLastPlayed")

    @property
    def is_op(self) -> bool:
        """Whether the account is an operator."""
        return self._call_sync("isOp")

    def set_op(self, value: bool) -> BridgeCall:
        """Set whether the account is an operator."""
        return self._call_ff("setOp", value)

    @property
    def is_whitelisted(self) -> bool:
        """Whether the account is on the server whitelist."""
        return self._call_sync("isWhitelisted")

    def set_whitelisted(self, value: bool) -> BridgeCall:
        """Set whether the account is on the server whitelist."""
        return self._call_ff("setWhitelisted", value)

    @property
    def is_banned(self) -> bool:
        """Whether the account is banned."""
        return self._call_sync("isBanned")

    @property
    def profile(self) -> PlayerProfile:
        """The Paper profile associated with this account."""
        return self._call_sync("getPlayerProfile")

    def get_statistic(self, stat: str, material_or_entity: str | None = None) -> int:
        """Get the value of an account statistic."""
        if material_or_entity is not None:
            return self._call_sync("getStatistic", stat, material_or_entity)
        return self._call_sync("getStatistic", stat)

    def set_statistic(self, stat: str, value: int, material_or_entity: str | None = None) -> BridgeCall:
        """Set an account statistic."""
        if material_or_entity is not None:
            return self._call_ff("setStatistic", stat, material_or_entity, value)
        return self._call_ff("setStatistic", stat, value)

    def increment_statistic(
        self,
        stat: str,
        amount: int = 1,
        material_or_entity: str | None = None,
    ) -> BridgeCall:
        """Increment an account statistic."""
        if material_or_entity is not None:
            return self._call_ff("incrementStatistic", stat, material_or_entity, amount)
        if amount != 1:
            return self._call_ff("incrementStatistic", stat, amount)
        return self._call_ff("incrementStatistic", stat)

    def decrement_statistic(
        self,
        stat: str,
        amount: int = 1,
        material_or_entity: str | None = None,
    ) -> BridgeCall:
        """Decrement an account statistic."""
        if material_or_entity is not None:
            return self._call_ff("decrementStatistic", stat, material_or_entity, amount)
        if amount != 1:
            return self._call_ff("decrementStatistic", stat, amount)
        return self._call_ff("decrementStatistic", stat)

    def get_persistent_data_value(
        self, key: NamespacedKey | str, value_type: PDCType[_PDCValueT]
    ) -> _PDCValueT | None:
        """Get a typed value from the offline account's persistent data."""
        if not isinstance(value_type, PDCType):
            raise TypeError("value_type must be a PDCType")
        return self._call_sync("getPDCValue", key, value_type.name)

    def has_persistent_data_value(
        self, key: NamespacedKey | str, value_type: PDCType[Any]
    ) -> bool:
        """Return whether the offline account has a value of this type."""
        if not isinstance(value_type, PDCType):
            raise TypeError("value_type must be a PDCType")
        return self._call_sync("hasPDCValue", key, value_type.name)


class Player(Entity):
    """Player API (inherits Entity)."""
    def __init__(self, handle: Optional[int] = None, type_name: Optional[str] = None, fields: Optional[Dict[str, Any]] = None, target: Optional[str] = None, uuid: Optional[str] = None, name: Optional[str] = None) -> None:
        """Initialise a new Player."""
        if isinstance(handle, str) and uuid is None and name is None and type_name is None and fields is None and target is None:
            try:
                import uuid as uuid_mod
                uuid_obj = uuid_mod.UUID(handle)
                uuid = str(uuid_obj)
            except Exception:
                name = handle

            handle = None

        if handle is None and uuid is not None and name is None:
            try:
                import uuid as uuid_mod
                uuid_obj = uuid if isinstance(uuid, uuid_mod.UUID) else uuid_mod.UUID(str(uuid))
                super().__init__(handle=None, type_name=type_name, fields=fields, target="ref", uuid=str(uuid_obj))
                return
            except Exception:
                name = str(uuid)

        if handle is None and name is not None:
            if fields is None:
                cached = _cache_get_player_uuid(str(name))
                if cached is not None:
                    fields = {"uuid": cached, "name": str(name)}

            super().__init__(handle=None, type_name=type_name, fields=fields, target="ref", ref_type="player_name", ref_id=str(name))
            return

        else:
            super().__init__(handle=handle, type_name=type_name, fields=fields, target=target)

    def send_message(self, message: str) -> BridgeCall:
        """Send a message."""
        return self._call_ff("sendMessage", message)

    def chat(self, message: str) -> BridgeCall:
        """Send a chat message as this player."""
        return self._call_ff("chat", message)

    def kick(self, reason: str = "") -> BridgeCall:
        """Kick the player."""
        return self._call_ff("kick", reason)

    def teleport(self, location: Location) -> BridgeCall:
        """Teleport to a location."""
        self._invalidate_field("location", "world")
        return self._call_ff("teleport", location)

    def give_exp(self, amount: int) -> BridgeCall:
        """Give experience points."""
        self._invalidate_field("exp", "level")
        return self._call_ff("giveExp", amount)

    def add_effect(self, effect: Effect) -> BridgeCall:
        """Add a effect."""
        return self._call_ff("addPotionEffect", effect)

    def remove_effect(self, effect_type: EffectType) -> BridgeCall:
        """Remove a effect."""
        return self._call_ff("removePotionEffect", effect_type)

    @property
    def effects(self) -> Any:
        """The effects value."""
        return self._call_sync("getActivePotionEffects")

    @property
    def scoreboard(self) -> Any:
        """The scoreboard value."""
        return self._call_sync("getScoreboard")


    @scoreboard.setter
    def scoreboard(self, scoreboard: Scoreboard) -> None:
        """Set the scoreboard."""
        self._call_sync("setScoreboard", scoreboard)
    def has_permission(self, permission: str) -> Any:
        """Check if permission exists."""
        return self._call("hasPermission", permission)

    @property
    def is_op(self) -> Any:
        """The is op value."""
        return self._call_sync("isOp")

    def set_op(self, value: bool) -> BridgeCall:
        """Set the op."""
        return self._call_ff("setOp", value)

    def add_permission(self, permission: str, value: bool = True) -> Any:
        """Add a permission."""
        return _connection.call(method="addPermission", args=[self, permission, value], target="permissions")

    def remove_permission(self, permission: str) -> Any:
        """Remove a permission."""
        return _connection.call(method="removePermission", args=[self, permission], target="permissions")

    @property
    def permission_groups(self) -> Any:
        """The permission groups value."""
        return _connection.call_sync(method="groups", args=[self], target="permissions")

    @property
    def primary_group(self) -> Any:
        """The primary group value."""
        return _connection.call_sync(method="primaryGroup", args=[self], target="permissions")

    def has_group(self, group: str) -> Any:
        """Check if group exists."""
        return _connection.call(method="hasGroup", args=[self, group], target="permissions")

    def add_group(self, group: str) -> Any:
        """Add a group."""
        return _connection.call(method="addGroup", args=[self, group], target="permissions")

    def remove_group(self, group: str) -> Any:
        """Remove a group."""
        return _connection.call(method="removeGroup", args=[self, group], target="permissions")

    def play_sound(self, sound: Sound | str, volume: float = 1.0, pitch: float = 1.0) -> BridgeCall:
        """Play a sound."""
        if isinstance(sound, str):
            sound = Sound.from_name(sound.upper())

        return self._call_ff("playSound", sound, volume, pitch)

    def send_action_bar(self, message: str) -> BridgeCall:
        """Send a action bar."""
        return self._call_ff("sendActionBar", message)

    def close_inventory(self) -> BridgeCall:
        """Close the player's currently open inventory."""
        return self._call("closeInventory")

    def send_title(self, title: str, subtitle: str = "", fade_in: int = 10, stay: int = 70, fade_out: int = 20) -> BridgeCall:
        """Send a title."""
        return self._call_ff("sendTitle", title, subtitle, fade_in, stay, fade_out)

    @property
    def tab_list_header(self) -> Any:
        """The tab list header value."""
        return self._call_sync("getTabListHeader")

    @tab_list_header.setter
    def tab_list_header(self, header: str) -> None:
        """Set the tab list header value."""
        self._call_sync("setTabListHeader", header)

    @property
    def tab_list_footer(self) -> Any:
        """The tab list footer value."""
        return self._call_sync("getTabListFooter")

    @tab_list_footer.setter
    def tab_list_footer(self, footer: str) -> None:
        """Set the tab list footer value."""
        self._call_sync("setTabListFooter", footer)

    def set_tab_list_header_footer(self, header: str = "", footer: str = "") -> BridgeCall:
        """Set the tab list header footer."""
        return self._call_ff("setTabListHeaderFooter", header, footer)

    @property
    def tab_list_name(self) -> Any:
        """The tab list name value."""
        return self._call_sync("getPlayerListName")

    @tab_list_name.setter
    def tab_list_name(self, name: str) -> None:
        """Set the tab list name value."""
        self._call_sync("setPlayerListName", name)

    @property
    def level(self) -> Any:
        """The level value."""
        return self._call_sync("getLevel")

    @level.setter
    def level(self, level: int) -> None:
        """Set the level value."""
        self._invalidate_field("level")
        self._call_sync("setLevel", level)

    @property
    def exp(self) -> Any:
        """The exp value."""
        return self._call_sync("getExp")

    @exp.setter
    def exp(self, exp: float) -> None:
        """Set the exp value."""
        self._invalidate_field("exp")
        self._call_sync("setExp", exp)

    @property
    def is_flying(self) -> Any:
        """The is flying value."""
        return self._call_sync("isFlying")

    @is_flying.setter
    def is_flying(self, value: bool) -> None:
        """Set the is flying value."""
        self._call_sync("setFlying", value)

    @property
    def is_gliding(self) -> bool:
        """Whether the player is gliding with an elytra."""
        return self._call_sync("isGliding")

    @property
    def is_swimming(self) -> bool:
        """Whether the player is swimming."""
        return self._call_sync("isSwimming")

    @property
    def is_sneaking(self) -> Any:
        """The is sneaking value."""
        return self._call_sync("isSneaking")

    @is_sneaking.setter
    def is_sneaking(self, value: bool) -> None:
        """Set the is sneaking value."""
        self._call_sync("setSneaking", value)

    @property
    def is_sprinting(self) -> Any:
        """The is sprinting value."""
        return self._call_sync("isSprinting")

    @is_sprinting.setter
    def is_sprinting(self, value: bool) -> None:
        """Set the is sprinting value."""
        self._call_sync("setSprinting", value)

    @property
    def is_hand_raised(self) -> bool:
        """Whether the player is currently using an item (holding right-click)."""
        return self._call_sync("isHandRaised")

    @property
    def hand_raised(self) -> Any:
        """The hand currently being used (main/off-hand), if any."""
        return self._call_sync("getHandRaised")

    @property
    def is_blocking(self) -> bool:
        """Whether the player is actively blocking (for example with a shield)."""
        return self._call_sync("isBlocking")

    @property
    def item_in_use(self) -> Any:
        """The item currently being used by the player."""
        return self._call_sync("getItemInUse")

    @property
    def item_in_use_ticks(self) -> int:
        """How many ticks the current item has been in use."""
        return self._call_sync("getItemInUseTicks")

    @property
    def is_sleeping(self) -> bool:
        """Whether the player is currently sleeping in a bed."""
        return self._call_sync("isSleeping")

    @property
    def sleep_ticks(self) -> int:
        """How long the player has been sleeping (ticks)."""
        return self._call_sync("getSleepTicks")

    @property
    def walk_speed(self) -> float:
        """The player's current walking speed multiplier."""
        return self._call_sync("getWalkSpeed")

    @property
    def fly_speed(self) -> float:
        """The player's current flying speed multiplier."""
        return self._call_sync("getFlySpeed")

    def set_walk_speed(self, speed: float) -> BridgeCall:
        """Set the walk speed."""
        return self._call_ff("setWalkSpeed", speed)

    def set_fly_speed(self, speed: float) -> BridgeCall:
        """Set the fly speed."""
        return self._call_ff("setFlySpeed", speed)

    @property
    def player_time(self) -> int:
        """Return the player's displayed time."""
        return self._call_sync("getPlayerTime")

    @property
    def player_time_offset(self) -> int:
        """Return the player's time offset from the world time."""
        return self._call_sync("getPlayerTimeOffset")

    @property
    def is_player_time_relative(self) -> bool:
        """Whether the player's time is relative to the world time."""
        return self._call_sync("isPlayerTimeRelative")

    def set_player_time(self, time: int, relative: bool = True) -> BridgeCall:
        """Set the player's time, relative to the world by default."""
        return self._call("setPlayerTime", time, relative)

    def reset_player_time(self) -> BridgeCall:
        """Restore the player's time to the world time."""
        return self._call("resetPlayerTime")

    @property
    def player_weather(self) -> Optional[WeatherType]:
        """Return the player's weather override, or None when unset."""
        return self._call_sync("getPlayerWeather")

    def set_player_weather(self, weather: WeatherType | str) -> BridgeCall:
        """Set the player's weather override."""
        if isinstance(weather, str):
            weather = WeatherType.from_name(weather)
        return self._call("setPlayerWeather", weather)

    def reset_player_weather(self) -> BridgeCall:
        """Remove the player's weather override."""
        return self._call("resetPlayerWeather")

    @property
    def health_scale(self) -> float:
        """Return the player's health display scale."""
        return self._call_sync("getHealthScale")

    @property
    def is_health_scaled(self) -> bool:
        """Whether the player has a custom health display scale."""
        return self._call_sync("isHealthScaled")

    def set_health_scale(self, scale: float) -> BridgeCall:
        """Set the player's displayed maximum health."""
        return self._call("setHealthScale", scale)

    def set_health_scaled(self, value: bool) -> BridgeCall:
        """Enable or disable the player's custom health display scale."""
        return self._call("setHealthScaled", value)

    @property
    def client_view_distance(self) -> int:
        """Return the view distance requested by the player's client."""
        return self._call_sync("getClientViewDistance")

    @property
    def is_allowing_server_listings(self) -> bool:
        """Return whether the client allows the player to appear in server listings."""
        return self._call_sync("isAllowingServerListings")

    @property
    def is_chat_colors_enabled(self) -> bool:
        """Return whether the client has chat colors enabled."""
        return self._call_sync("isChatColorsEnabled")

    @property
    def is_text_filtering_enabled(self) -> bool:
        """Return whether the client has text filtering enabled."""
        return self._call_sync("isTextFilteringEnabled")

    @property
    def chat_visibility(self) -> ChatVisibility:
        """Return the client's chat visibility setting."""
        return self._call_sync("getChatVisibility")

    @property
    def main_hand(self) -> MainHand:
        """Return the main hand selected in the player's client settings."""
        return self._call_sync("getMainHand")

    @property
    def particle_visibility(self) -> ParticleVisibility:
        """Return the client's particle visibility setting."""
        return self._call_sync("getParticleVisibility")

    @property
    def skin_parts(self) -> PlayerSkinParts:
        """Return a snapshot of the skin parts enabled by the player's client."""
        return self._call_sync("getSkinParts")

    @property
    def current_input(self) -> PlayerInput:
        """Return a snapshot of the player's current movement controls."""
        return self._call_sync("getCurrentInput")

    @property
    def view_distance(self) -> int:
        """Return the view distance currently used for this player."""
        return self._call_sync("getViewDistance")

    def set_view_distance(self, distance: int) -> BridgeCall:
        """Set the view distance used for this player."""
        return self._call("setViewDistance", distance)

    @property
    def simulation_distance(self) -> int:
        """Return the simulation distance currently used for this player."""
        return self._call_sync("getSimulationDistance")

    def set_simulation_distance(self, distance: int) -> BridgeCall:
        """Set the simulation distance used for this player."""
        return self._call("setSimulationDistance", distance)

    @property
    def spectator_target(self) -> Optional[Entity]:
        """Return the entity this spectator is following, or None."""
        return self._call_sync("getSpectatorTarget")

    def set_spectator_target(self, target: Optional[Entity]) -> BridgeCall:
        """Set the spectator camera target; the player must be in spectator mode."""
        return self._call("setSpectatorTarget", target)

    @property
    def player_list_order(self) -> int:
        """Return this player's ordering value in the player list."""
        return self._call_sync("getPlayerListOrder")

    def set_player_list_order(self, order: int) -> BridgeCall:
        """Set this player's ordering value in the player list."""
        return self._call("setPlayerListOrder", order)

    @property
    def idle_duration_seconds(self) -> float:
        """Return the time since this player's last activity, in seconds."""
        return self._call_sync("getIdleDurationSeconds")

    def reset_idle_duration(self) -> BridgeCall:
        """Reset this player's idle duration."""
        return self._call("resetIdleDuration")

    def set_custom_chat_completions(self, completions: List[str]) -> BridgeCall:
        """Replace this player's custom chat completion suggestions."""
        return self._call("setCustomChatCompletions", completions)

    def add_custom_chat_completions(self, completions: List[str]) -> BridgeCall:
        """Add custom chat completion suggestions for this player."""
        return self._call("addCustomChatCompletions", completions)

    def remove_custom_chat_completions(self, completions: List[str]) -> BridgeCall:
        """Remove custom chat completion suggestions for this player."""
        return self._call("removeCustomChatCompletions", completions)

    @property
    def name(self) -> Any:
        """The name value."""
        return self.fields.get("name")

    @property
    def uuid(self) -> str:
        """The uuid value."""
        if "uuid" in self.fields:
            return str(self.fields["uuid"])

        ref_type = getattr(self, "_ref_type", None)
        ref_id = getattr(self, "_ref_id", None)

        if ref_type == "player" and ref_id:
            try:
                return str(uuid.UUID(str(ref_id)))
            except Exception:
                pass

        if ref_type == "player_name" and ref_id:
            cached = _cache_get_player_uuid(str(ref_id))
            if cached is not None:
                return cached

        try:
            if self._handle is None and self._target == "ref":
                result = _connection.call_sync(
                    method="call",
                    args=[self._ref_type, self._ref_id, "getUniqueId", []],
                    target="ref",
                )
            else:
                result = _connection.call_sync(method="getUniqueId", handle=self._handle, target=self._target)

            if result is not None:
                result_text = str(result)
                self.fields["uuid"] = result_text
                if ref_type == "player_name" and ref_id:
                    _cache_set_player_uuid(str(ref_id), result_text)

                return result_text

            raise Exception(f"Could not get UUID: {self}") # sourcery skip: raise-specific-error

        except Exception as exc:
            raise BridgeError(f"Failed to synchronously resolve uuid: {exc}") from exc

    @property
    def location(self) -> Any:
        """The location value."""
        return self._call_sync("getLocation")

    @property
    def world(self) -> Any:
        """The world value."""
        return self._call_sync("getWorld")

    @property
    def game_mode(self) -> Any:
        """The game mode value."""
        return self._call_sync("getGameMode")


    @game_mode.setter
    def game_mode(self, mode: GameMode) -> None:
        """Set the game mode."""
        self._invalidate_field("gameMode", "game_mode")
        self._call_sync("setGameMode", mode)
    @property
    def health(self) -> Any:
        """The health value."""
        return self._call_sync("getHealth")


    @health.setter
    def health(self, health: float) -> None:
        """Set the health."""
        self._invalidate_field("health")
        self._call_sync("setHealth", health)
    @property
    def food_level(self) -> Any:
        """The food level value."""
        return self._call_sync("getFoodLevel")


    @food_level.setter
    def food_level(self, level: int) -> None:
        """Set the food level."""
        self._invalidate_field("foodLevel", "food_level")
        self._call_sync("setFoodLevel", level)
    def set_resource_pack(self, url: str, hash: str = "", prompt: str | None = None, required: bool = False) -> BridgeCall:
        """Set the player's resource pack."""
        return self._call("setResourcePack", url, hash, required, prompt)

    @property
    def resource_pack_status(self) -> ResourcePackStatus | None:
        """Return the latest resource-pack status reported by the client, if available."""
        return self._call_sync("getResourcePackStatus")

    @property
    def has_resource_pack(self) -> bool:
        """Return whether the client currently has a resource pack."""
        return self._call_sync("hasResourcePack")

    def add_resource_pack(
        self,
        pack_id: str,
        url: str,
        hash: str,
        prompt: str | None = None,
        required: bool = False,
    ) -> BridgeCall:
        """Add a resource pack with a stable UUID, allowing multiple packs per player."""
        return self._call("addResourcePack", pack_id, url, hash, prompt, required)

    def remove_resource_pack(self, pack_id: str) -> BridgeCall:
        """Remove the resource pack identified by its UUID."""
        return self._call("removeResourcePack", pack_id)

    def remove_resource_packs(self) -> BridgeCall:
        """Remove all resource packs currently sent to the player."""
        return self._call("removeResourcePacks")

    @async_task
    async def retrieve_cookie(self, key: NamespacedKey) -> bytes | None:
        """Retrieve a client cookie by key, or return None if it is not present."""
        value = await self._call("retrieveCookie", key)
        if value is None:
            return None
        if not isinstance(value, list) or any(type(item) is not int for item in value):
            raise TypeError("Paper returned cookie data in an unsupported format")
        return bytes(item & 0xFF for item in value)

    def store_cookie(self, key: NamespacedKey, value: bytes | bytearray | memoryview) -> BridgeCall:
        """Store cookie bytes on the player's client under a namespaced key."""
        if not isinstance(value, (bytes, bytearray, memoryview)):
            raise TypeError("Cookie data must be bytes-like")
        return self._call("storeCookie", key, list(value))

    @property
    def inventory(self) -> Any:
        """The inventory value."""
        if self._handle is None and self._target == "ref":
            ref_id = self._ref_id or self.fields.get("uuid") or self.fields.get("name")
            if ref_id:
                return Inventory(handle=None, target="ref", ref_type="player_inventory", ref_id=str(ref_id))

        return self._call_sync("getInventory")

    @property
    def held_item(self) -> Any:
        """The item in the player's main hand."""
        return self.inventory._call_sync("getItemInMainHand")

    @property
    def selected_slot(self) -> int:
        """The player's currently selected hotbar slot (0-8)."""
        return self.inventory._call_sync("getHeldItemSlot")

    # -- freeze / vanish helpers (client-side only, no Java counterpart) ------
    _frozen_players: Dict[str, Any] = {}  # uuid -> frozen Location
    _freeze_loop_started: bool = False
    _vanished_players: set = set()

    def freeze(self) -> None:
        """Prevent the player from moving by locking their position."""
        Player._frozen_players[self.uuid] = self.location
        Player._start_freeze_loop()

    def unfreeze(self) -> None:
        """Remove all freeze effects from the player."""
        Player._frozen_players.pop(self.uuid, None)

    @property
    def is_frozen(self) -> bool:
        """The is frozen value."""
        return self.uuid in Player._frozen_players

    @staticmethod
    def _start_freeze_loop() -> None:
        """Start a loop that continuously freezes the player."""
        if Player._freeze_loop_started:
            return

        Player._freeze_loop_started = True

        async def _loop() -> None:
            """Loop until cancelled, re-applying the effect."""
            while _connection is not None and _connection._thread.is_alive():
                for uuid, loc in list(Player._frozen_players.items()):
                    try:
                        p = Player(uuid=uuid)
                        p.teleport(loc)
                    except Exception:
                        pass

                await _connection.wait(1)

        asyncio.ensure_future(_loop())

    def vanish(self) -> None:
        """Hide this player from all others."""
        Player._vanished_players.add(self.uuid)
        _connection.call(method="vanish", args=[self], target="player_util")

    def unvanish(self) -> None:
        """Make the player visible again to all players."""
        Player._vanished_players.discard(self.uuid)
        _connection.call(method="unvanish", args=[self], target="player_util")

    @property
    def is_vanished(self) -> bool:
        """The is vanished value."""
        return self.uuid in Player._vanished_players

    # -- extension integration helpers ----------------------------------------
    _default_bank: Any = None
    _default_mana_store: Any = None
    _default_level_system: Any = None

    @property
    def balance(self) -> float:
        """Shortcut: returns balance from the default Bank (set via ``Player._default_bank``)."""
        if Player._default_bank is None:
            raise RuntimeError("No default bank set — assign Player._default_bank first")

        return Player._default_bank.balance(self)

    def deposit(self, amount: float) -> None:
        """Deposit money into the player's account."""
        if Player._default_bank is None:
            raise RuntimeError("No default bank set")

        Player._default_bank.deposit(self, amount)

    def withdraw(self, amount: float) -> None:
        """Withdraw money from the player's account."""
        if Player._default_bank is None:
            raise RuntimeError("No default bank set")

        Player._default_bank.withdraw(self, amount)

    @property
    def mana(self) -> float:
        """Shortcut: current mana from the default ManaStore."""
        if Player._default_mana_store is None:
            raise RuntimeError("No default ManaStore set — assign Player._default_mana_store first")

        return Player._default_mana_store[self]

    @mana.setter
    def mana(self, value: float) -> None:
        """Set the mana value."""
        if Player._default_mana_store is None:
            raise RuntimeError("No default ManaStore set")

        Player._default_mana_store._set(self, value)

    @property
    def xp(self) -> float:
        """Shortcut: XP from the default LevelSystem."""
        if Player._default_level_system is None:
            raise RuntimeError("No default LevelSystem set — assign Player._default_level_system first")

        return Player._default_level_system.xp(self)

    @property
    def player_level(self) -> int:
        """Shortcut: level from the default LevelSystem (distinct from the vanilla level value)."""
        if Player._default_level_system is None:
            raise RuntimeError("No default LevelSystem set")

        return Player._default_level_system.level(self)

    @property
    def absorption(self) -> float:
        """The absorption value."""
        return self._call_sync("getAbsorptionAmount")

    @absorption.setter
    def absorption(self, value: float) -> None:
        """Set the absorption value."""
        self._call_sync("setAbsorptionAmount", value)

    @property
    def saturation(self) -> float:
        """The saturation value."""
        return self._call_sync("getSaturation")

    @saturation.setter
    def saturation(self, value: float) -> None:
        """Set the saturation value."""
        self._call_sync("setSaturation", value)

    @property
    def exhaustion(self) -> float:
        """The exhaustion value."""
        return self._call_sync("getExhaustion")

    @exhaustion.setter
    def exhaustion(self, value: float) -> None:
        """Set the exhaustion value."""
        self._call_sync("setExhaustion", value)

    @property
    def attack_cooldown(self) -> float:
        """The attack cooldown value."""
        return self._call_sync("getAttackCooldown")

    @property
    def allow_flight(self) -> bool:
        """The allow flight value."""
        return self._call_sync("getAllowFlight")

    @allow_flight.setter
    def allow_flight(self, value: bool) -> None:
        """Set the allow flight value."""
        self._call_sync("setAllowFlight", value)

    @property
    def locale(self) -> str:
        """The locale value."""
        return self._call_sync("getLocale")

    @property
    def ping(self) -> int:
        """The ping value."""
        return self._call_sync("getPing")

    @property
    def client_brand(self) -> str:
        """The client brand value."""
        return self._call_sync("getClientBrandName")

    # --- Methods needing Java handlers ---
    def hide_player(self, other: Player) -> BridgeCall:
        """Hide this player from another player."""
        return self._call_ff("hidePlayer", other)

    def show_player(self, other: Player) -> BridgeCall:
        """Show this player to another player."""
        return self._call_ff("showPlayer", other)

    def can_see(self, other: Player) -> bool:
        """Check if this player can see another player."""
        return self._call_sync("canSee", other)

    def open_book(self, item: Item) -> BridgeCall:
        """Open a written book for the player."""
        return self._call_ff("openBook", item)

    def send_block_change(self, location: Location, material: str) -> BridgeCall:
        """Send a block change."""
        return self._call_ff("sendBlockChange", location, material)

    def send_particle(self, particle: str, location: Location, count: int = 1, offset_x: float = 0, offset_y: float = 0, offset_z: float = 0, extra: float = 0) -> BridgeCall:
        """Send a particle."""
        return self._call_ff("sendParticle", particle, location, count, offset_x, offset_y, offset_z, extra)

    def get_cooldown(self, material: str) -> int:
        """Get the remaining cooldown ticks for a material."""
        return self._call_sync("getCooldown", material)

    def set_cooldown(self, material: str, ticks: int) -> BridgeCall:
        """Set the cooldown."""
        return self._call_ff("setCooldown", material, ticks)

    def has_cooldown(self, material: str) -> bool:
        """Check if cooldown exists."""
        return self._call_sync("hasCooldown", material)

    def get_statistic(self, stat: str, material_or_entity: str | None = None) -> int:
        """Get the value of a player statistic."""
        if material_or_entity is not None:
            return self._call_sync("getStatistic", stat, material_or_entity)

        return self._call_sync("getStatistic", stat)

    def set_statistic(self, stat: str, value: int, material_or_entity: str | None = None) -> BridgeCall:
        """Set the statistic."""
        if material_or_entity is not None:
            return self._call_ff("setStatistic", stat, material_or_entity, value)
        return self._call_ff("setStatistic", stat, value)

    @property
    def max_health(self) -> float:
        """The max health value."""
        return self._call_sync("getMaxHealth")

    @max_health.setter
    def max_health(self, value: float) -> None:
        """Set the max health value."""
        self._invalidate_field("health")
        self._call_sync("setMaxHealth", value)

    @property
    def bed_spawn_location(self) -> Location | None:
        """The bed spawn location value."""
        data = self._call_sync("getBedSpawnLocation")
        if data is None:
            return None

        if isinstance(data, dict):
            return Location(fields=data)

        return data

    @bed_spawn_location.setter
    def bed_spawn_location(self, location: Location | None) -> None:
        """Set the bed spawn location value."""
        self._call_sync("setBedSpawnLocation", location)

    @bed_spawn_location.deleter
    def bed_spawn_location(self) -> None:
        """Return the player's bed spawn location."""
        self._call_sync("setBedSpawnLocation", None)

    @property
    def compass_target(self) -> Location:
        """The compass target value."""
        data = self._call_sync("getCompassTarget")
        if isinstance(data, dict):
            return Location(fields=data)

        return data

    @compass_target.setter
    def compass_target(self, location: Location) -> None:
        """Set the compass target value."""
        self._call_sync("setCompassTarget", location)

    # --- PersistentDataContainer ---
    @property
    def persistent_data(self) -> dict[str, str]:
        """Return the player's persistent data as a dictionary."""
        return self._call_sync("getPDC")

    def get_persistent_data(self) -> dict[str, str]:
        """Compatibility method; prefer the ``persistent_data`` property."""
        return self.persistent_data

    def set_persistent_data(self, key: NamespacedKey | str, value: str) -> BridgeCall:
        """Set the persistent data."""
        return self._call_ff("setPDC", key, value)

    def remove_persistent_data(self, key: NamespacedKey | str) -> BridgeCall:
        """Remove a persistent data."""
        return self._call("removePDC", key)

    def has_persistent_data(self, key: NamespacedKey | str) -> bool:
        """Check if persistent data exists."""
        return self._call_sync("hasPDC", key)

    def get_persistent_data_value(
        self, key: NamespacedKey | str, value_type: PDCType[_PDCValueT]
    ) -> _PDCValueT | None:
        """Read a persistent value using an explicit Bukkit primitive type."""
        if not isinstance(value_type, PDCType):
            raise TypeError("value_type must be a PDCType")
        return self._call_sync("getPDCValue", key, value_type.name)

    def set_persistent_data_value(
        self, key: NamespacedKey | str, value_type: PDCType[_PDCValueT], value: _PDCValueT
    ) -> BridgeCall:
        """Write a persistent value using an explicit Bukkit primitive type."""
        if not isinstance(value_type, PDCType):
            raise TypeError("value_type must be a PDCType")
        return self._call("setPDCValue", key, value_type.name, value)

    def has_persistent_data_value(
        self, key: NamespacedKey | str, value_type: PDCType[Any]
    ) -> bool:
        """Check whether a key is stored using the requested primitive type."""
        if not isinstance(value_type, PDCType):
            raise TypeError("value_type must be a PDCType")
        return self._call_sync("hasPDCValue", key, value_type.name)

class World(ProxyBase):
    """World API."""
    def __init__(self, handle: Optional[int] = None, type_name: Optional[str] = None, fields: Optional[Dict[str, Any]] = None, target: Optional[str] = None, name: Optional[str] = None) -> None:
        """Initialise a new World."""
        if handle is None and name is not None:
            super().__init__(handle=None, type_name=type_name, fields=fields, target="ref", ref_type="world", ref_id=str(name))
            self.fields.setdefault("name", str(name))
        else:
            super().__init__(handle=handle, type_name=type_name, fields=fields, target=target)

    def get_persistent_data_value(self, key: NamespacedKey | str, value_type: PDCType[_PDCValueT]) -> _PDCValueT | None:
        if not isinstance(value_type, PDCType):
            raise TypeError("value_type must be a PDCType")
        return self._call_sync("getWorldPDCValue", key, value_type.name)

    def set_persistent_data_value(self, key: NamespacedKey | str, value_type: PDCType[_PDCValueT], value: _PDCValueT) -> BridgeCall:
        if not isinstance(value_type, PDCType):
            raise TypeError("value_type must be a PDCType")
        return self._call("setWorldPDCValue", key, value_type.name, value)

    def remove_persistent_data_value(self, key: NamespacedKey | str) -> BridgeCall:
        """Remove a persistent value regardless of its stored type."""
        return self._call("removeWorldPDCValue", key)

    def has_persistent_data_value(self, key: NamespacedKey | str, value_type: PDCType[Any]) -> bool:
        if not isinstance(value_type, PDCType):
            raise TypeError("value_type must be a PDCType")
        return self._call_sync("hasWorldPDCValue", key, value_type.name)

    def block_at(self, x: int, y: int, z: int) -> Any:
        """Get the block at the given coordinates."""
        return self._call("getBlockAt", x, y, z)

    def biome_at(self, x: int, y: int, z: int) -> Biome:
        """Get the biome at the given block coordinates."""
        return self._call_sync("getBiome", x, y, z)

    def set_biome(self, x: int, y: int, z: int, biome: Biome | str) -> BridgeCall:
        """Set the biome at the given block coordinates."""
        if isinstance(biome, str):
            biome = Biome.from_name(biome)
        return self._call("setBiome", x, y, z, biome)

    def spawn_entity(self, location: Location, entity_type: EntityType | str, **kwargs: Any) -> Any:
        """Spawn an entity at the given location."""
        if isinstance(entity_type, str):
            entity_type = EntityType.from_name(entity_type)

        try:
            return self._call("spawnEntity", location, entity_type, **kwargs)
        except BridgeError as exc:
            if "Method not found: spawnEntity" in str(exc):
                return self._call("spawn", location, entity_type, **kwargs)

            raise

    def chunk_at(self, x: int, z: int) -> Any:
        """Get the chunk at the given coordinates."""
        return self._call("getChunkAt", x, z)

    def spawn(self, location: Location, entity_cls: type, **kwargs: Any) -> Any:
        """Spawn the entity."""
        if isinstance(entity_cls, (EntityType, str)):
            return self.spawn_entity(location, entity_cls, **kwargs)

        return self._call("spawn", location, entity_cls, **kwargs)

    @property
    def time(self) -> WorldTime:
        """The time of day as a WorldTime (compares equal to its tick count)."""
        return WorldTime(self._call_sync("getTime"))

    @time.setter
    def time(self, time: int) -> None:
        """Set the time value."""
        self._call_sync("setTime", time)


    def at_time(self, time: WorldTime | int) -> Any:
        """Schedule a callback at a specific world time."""
        if isinstance(time, WorldTime):
            target_ticks = time.ticks
        else:
            target_ticks = int(time) % 24000

        world_name_raw = self.fields.get("name")
        if isinstance(world_name_raw, str) and world_name_raw:
            world_name = world_name_raw
        else:
            ref_id = getattr(self, "_ref_id", None)
            world_name = ref_id if isinstance(ref_id, str) and ref_id else "world"

        def decorator(handler: Callable[..., Any]) -> Callable[..., Any]:
            """Register the decorated function as the time callback."""
            _at_time_handlers.setdefault(world_name, []).append((target_ticks, handler))
            _start_at_time_loop()
            return handler

        return decorator

    @property
    def difficulty(self) -> Any:
        """The difficulty value."""
        return self._call_sync("getDifficulty")

    @difficulty.setter
    def difficulty(self, difficulty: Difficulty) -> None:
        """Set the difficulty value."""
        self._call_sync("setDifficulty", difficulty)

    def spawn_particle(self, particle: Particle, location: Location, count: int = 1, offset_x: float = 0, offset_y: float = 0, offset_z: float = 0, extra: float = 0, data: Any=None, force: bool = False) -> Any:
        """Spawn particles at a location.

        Args:
            data: Particle-specific data (e.g. DustOptions for DUST). Most particles don't accept data.
        """
        # Particles that accept data arguments (Bukkit Particle.getDataType() != Void)
        _PARTICLES_WITH_DATA = frozenset({
            "BLOCK", "BLOCK_MARKER", "FALLING_DUST", "DUST", "DUST_COLOR_TRANSITION",
            "ITEM", "SCULK_CHARGE", "SHRIEK", "VIBRATION", "TRAIL",
            "ENTITY_EFFECT",
        })
        name = particle.name if hasattr(particle, 'name') else str(particle)
        if data is not None and name.upper() not in _PARTICLES_WITH_DATA:
            raise ValueError(
                f"Particle {name} does not accept data. "
                f"Only these particles accept data: {', '.join(sorted(_PARTICLES_WITH_DATA))}"
            )
        if data is not None:
            return self._call("spawnParticle", particle, location, count, offset_x, offset_y, offset_z, data)
        return self._call("spawnParticle", particle, location, count, offset_x, offset_y, offset_z, extra, force)

    def play_sound(self, location: Location, sound: Sound, volume: float = 1.0, pitch: float = 1.0) -> Any:
        """Play a sound."""
        return self._call("playSound", location, sound, volume, pitch)

    def strike_lightning(self, location: Location) -> Any:
        """Strike lightning at a location."""
        return self._call("strikeLightning", location)

    def strike_lightning_effect(self, location: Location) -> Any:
        """Strike a visual-only lightning bolt at a location."""
        return self._call("strikeLightningEffect", location)

    @property
    def spawn_location(self) -> Any:
        """The spawn location value."""
        return self._call_sync("getSpawnLocation")

    @spawn_location.setter
    def spawn_location(self, location: Location) -> None:
        """Set the spawn location value."""
        self._call_sync("setSpawnLocation", location)

    @property
    def full_time(self) -> Any:
        """The full time value."""
        return self._call_sync("getFullTime")

    @full_time.setter
    def full_time(self, time: int) -> None:
        """Set the full time value."""
        self._call_sync("setFullTime", time)

    @property
    def has_storm(self) -> Any:
        """The has storm value."""
        return self._call_sync("hasStorm")

    @has_storm.setter
    def has_storm(self, value: bool) -> None:
        """Set the has storm value."""
        self._call_sync("setStorm", value)

    @property
    def is_thundering(self) -> Any:
        """The is thundering value."""
        return self._call_sync("isThundering")

    @is_thundering.setter
    def is_thundering(self, value: bool) -> None:
        """Set the is thundering value."""
        self._call_sync("setThundering", value)

    @property
    def weather_duration(self) -> Any:
        """The weather duration value."""
        return self._call_sync("getWeatherDuration")

    @weather_duration.setter
    def weather_duration(self, ticks: int) -> None:
        """Set the weather duration value."""
        self._call_sync("setWeatherDuration", ticks)

    @property
    def thunder_duration(self) -> Any:
        """The thunder duration value."""
        return self._call_sync("getThunderDuration")

    @thunder_duration.setter
    def thunder_duration(self, ticks: int) -> None:
        """Set the thunder duration value."""
        self._call_sync("setThunderDuration", ticks)

    @property
    def players(self) -> list[Player]:
        """The players value."""
        return self._call_sync("getPlayers")

    @property
    def entities(self) -> list[Entity]:
        """The entities value."""
        return self._call_sync('getEntities')

    @property
    def name(self) -> Any:
        """The name value."""
        return self.fields.get("name")

    @property
    def uuid(self) -> Any:
        """The uuid value."""
        return self.fields.get("uuid")

    @property
    def environment(self) -> Any:
        """The environment value."""
        return self.fields.get("environment")

    @property
    def min_height(self) -> int:
        """The world's minimum build height."""
        return self._call_sync("getMinHeight")

    @property
    def max_height(self) -> int:
        """The world's maximum build height."""
        return self._call_sync("getMaxHeight")

    @property
    def sea_level(self) -> int:
        """The world's sea level."""
        return self._call_sync("getSeaLevel")

    def is_chunk_generated(self, chunk_x: int, chunk_z: int) -> bool:
        """Return whether a chunk has been generated without loading it."""
        return self._call_sync("isChunkGenerated", chunk_x, chunk_z)

    def set_block(self, x: int, y: int, z: int, material: Any, apply_physics: bool = False) -> Any:
        """Set the block."""
        if isinstance(material, str):
            if not material.strip():
                raise BridgeError("Invalid material: empty string")
            material = Material.from_name(material.upper())

        return _connection.call(
            target="region",
            method="setBlock",
            args=[self, x, y, z, material, apply_physics],
        )

    def fill(self, pos1: Any, pos2: Any, material: Any, apply_physics: bool = False) -> Any:
        """Fill a rectangular region with a block type."""
        x1, y1, z1 = _extract_xyz(pos1)
        x2, y2, z2 = _extract_xyz(pos2)
        if isinstance(material, str):
            material = Material.from_name(material.upper())

        return _connection.call(target="region", method="fill", args=[self, int(x1), int(y1), int(z1), int(x2), int(y2), int(z2), material, apply_physics])

    def replace(self, pos1: Any, pos2: Any, from_material: Any, to_material: Any) -> Any:
        """Replace blocks of one type with another in a region."""
        x1, y1, z1 = _extract_xyz(pos1)
        x2, y2, z2 = _extract_xyz(pos2)
        if isinstance(from_material, str):
            from_material = Material.from_name(from_material.upper())

        if isinstance(to_material, str):
            to_material = Material.from_name(to_material.upper())

        return _connection.call(target="region", method="replace", args=[self, int(x1), int(y1), int(z1), int(x2), int(y2), int(z2), from_material, to_material])

    def fill_sphere(self, center: Any, radius: float, material: Any, hollow: bool = False) -> Any:
        """Fill a sphere of blocks at a location."""
        cx, cy, cz = _extract_xyz(center)
        if isinstance(material, str):
            material = Material.from_name(material.upper())

        return _connection.call(
            target="region",
            method="sphere",
            args=[self, float(cx), float(cy), float(cz), radius, material, hollow],
        )

    def fill_cylinder(self, center: Any, radius: float, height: int, material: Any, hollow: bool = False) -> Any:
        """Fill a cylinder of blocks at a location."""
        cx, cy, cz = _extract_xyz(center)
        if isinstance(material, str):
            material = Material.from_name(material.upper())

        return _connection.call(
            target="region",
            method="cylinder",
            args=[
                self,
                float(cx),
                float(cy),
                float(cz),
                radius,
                height,
                material,
                hollow,
            ],
        )

    def fill_line(self, start: Any, end: Any, material: Any) -> Any:
        """Fill a line of blocks between two points."""
        x1, y1, z1 = _extract_xyz(start)
        x2, y2, z2 = _extract_xyz(end)
        if isinstance(material, str):
            material = Material.from_name(material.upper())

        return _connection.call(target="region", method="line", args=[self, float(x1), float(y1), float(z1), float(x2), float(y2), float(z2), material])

    def particle_line(self, start: Any, end: Any, particle: Any, density: float = 4.0, offset_x: float = 0, offset_y: float = 0, offset_z: float = 0, extra: float = 0) -> Any:
        """Spawn particles along a line between two points."""
        x1, y1, z1 = _extract_xyz(start)
        x2, y2, z2 = _extract_xyz(end)
        if isinstance(particle, str):
            particle = Particle.from_name(particle.upper())

        return _connection.call(target="particles", method="line", args=[self, particle, float(x1), float(y1), float(z1), float(x2), float(y2), float(z2), float(density), float(offset_x), float(offset_y), float(offset_z), float(extra)])

    def particle_sphere(self, center: Any, radius: float, particle: Any, density: float = 4.0, hollow: bool = True, offset_x: float = 0, offset_y: float = 0, offset_z: float = 0, extra: float = 0) -> Any:
        """Spawn particles in a sphere shape."""
        cx, cy, cz = _extract_xyz(center)
        if isinstance(particle, str):
            particle = Particle.from_name(particle.upper())

        return _connection.call(target="particles", method="sphere", args=[self, particle, float(cx), float(cy), float(cz), float(radius), float(density), hollow, float(offset_x), float(offset_y), float(offset_z), float(extra)])

    def particle_cube(self, pos1: Any, pos2: Any, particle: Any, density: float = 4.0, hollow: bool = True, offset_x: float = 0, offset_y: float = 0, offset_z: float = 0, extra: float = 0) -> Any:
        """Spawn particles in a cube shape."""
        x1, y1, z1 = _extract_xyz(pos1)
        x2, y2, z2 = _extract_xyz(pos2)
        if isinstance(particle, str):
            particle = Particle.from_name(particle.upper())

        return _connection.call(target="particles", method="cube", args=[self, particle, float(x1), float(y1), float(z1), float(x2), float(y2), float(z2), float(density), hollow, float(offset_x), float(offset_y), float(offset_z), float(extra)])

    def particle_ring(self, center: Any, radius: float, particle: Any, density: float = 4.0, offset_x: float = 0, offset_y: float = 0, offset_z: float = 0, extra: float = 0) -> Any:
        """Spawn particles in a ring shape."""
        cx, cy, cz = _extract_xyz(center)
        if isinstance(particle, str):
            particle = Particle.from_name(particle.upper())

        return _connection.call(target="particles", method="ring", args=[self, particle, float(cx), float(cy), float(cz), float(radius), float(density), float(offset_x), float(offset_y), float(offset_z), float(extra)])

    def spawn_at_player(self, player: Player, entity_type: Any, offset: Any = None, **kwargs: Any) -> Any:
        """Spawn an entity at a player's location."""
        loc = player.location
        if offset is not None:
            ox, oy, oz = _extract_xyz(offset)
            loc = Location(loc.x + ox, loc.y + oy, loc.z + oz, loc.world, loc.yaw, loc.pitch)

        return self.spawn_entity(loc, entity_type, **kwargs)

    def spawn_projectile(self, shooter: Entity, entity_type: Any, velocity: Any = None, **kwargs: Any) -> Any:
        """Launch a projectile from a player."""
        loc = shooter.location
        if isinstance(entity_type, str):
            entity_type = EntityType.from_name(entity_type)

        if velocity is not None:
            if isinstance(velocity, (list, tuple)):
                vel = cast(List[Any], velocity)
                if len(vel) >= 3:
                    kwargs["velocity"] = [float(vel[0]), float(vel[1]), float(vel[2])]
            elif isinstance(velocity, (Vector, SimpleNamespace)):
                kwargs["velocity"] = [float(velocity.x), float(velocity.y), float(velocity.z)]
            elif hasattr(velocity, "x") and hasattr(velocity, "y") and hasattr(velocity, "z"):
                v: Any = velocity
                kwargs["velocity"] = [float(v.x), float(v.y), float(v.z)]

        return self.spawn_entity(loc, entity_type, **kwargs)

    def spawn_with_nbt(self, location: Location, entity_type: Any, nbt: str, **kwargs: Any) -> Any:
        """Spawn an entity with NBT data."""
        kwargs["nbt"] = nbt
        return self.spawn_entity(location, entity_type, **kwargs)

    def create_explosion(self, location: Location, power: float = 4.0, fire: bool = False) -> Any:
        """Create an explosion at the given location."""
        return self._call("createExplosion", location, float(power), fire)

    def entities_near(self, location: Location, radius: float) -> list[Entity]:
        """Get all entities within radius of the location."""
        return self._call_sync("getNearbyEntities", location, float(radius), float(radius), float(radius))

    def blocks_near(self, location: Location, radius: int) -> list:
        """Get all blocks within a cubic radius of the location."""
        blocks = []
        cx, cy, cz = int(location.x), int(location.y), int(location.z)
        for dx in range(-radius, radius + 1):
            for dy in range(-radius, radius + 1):
                for dz in range(-radius, radius + 1):
                    blocks.append(Block(world=self, x=cx + dx, y=cy + dy, z=cz + dz))

        return blocks

    @property
    def seed(self) -> int:
        """The seed value."""
        return self._call_sync("getSeed")

    @property
    def pvp(self) -> bool:
        """The pvp value."""
        return self._call_sync("getPVP")

    @pvp.setter
    def pvp(self, value: bool) -> None:
        """Set the pvp value."""
        self._call_sync("setPVP", value)

    def __contains__(self, entity: Any) -> bool:
        """Check if an entity is in this world: ``entity in world``."""
        if hasattr(entity, 'world'):
            ew = entity.world
            if hasattr(ew, 'name'):
                return ew.name == self.name

        return False

    # --- Game Rules ---
    def get_game_rule(self, rule: str) -> bool | int | None:
        """Get or set a game rule value."""
        return self._call_sync("getGameRule", rule)

    def set_game_rule(self, rule: str, value: bool | int) -> BridgeCall:
        """Set the game rule."""
        return self._call("setGameRule", rule, value)

    @property
    def game_rules(self) -> dict[str, bool | int]:
        """The game rules value."""
        return self._call_sync("getGameRules")

    # --- World Border ---
    @property
    def world_border(self) -> WorldBorderSettings:
        """The world border value."""
        return self._call_sync("getWorldBorder")

    @world_border.setter
    def world_border(self, settings: WorldBorderSettings) -> None:
        """Set the world border value."""
        self._call_sync("setWorldBorder", settings)

    def is_inside_border(self, location: Location) -> bool:
        """Return whether a location is inside this world's border."""
        return self._call_sync("isInsideBorder", location)

    # --- Terrain Queries ---
    def get_highest_block_at(self, x: int, z: int) -> Block:
        """Return the highest non-air block at the given x/z coordinates."""
        data = self._call_sync("getHighestBlockAt", x, z)
        if isinstance(data, dict):
            return Block(world=self, x=data.get("x", x), y=data.get("y", 0), z=data.get("z", z))

        return data

    def generate_tree(self, location: Location, tree_type: str) -> bool:
        """Generate a tree at the given location."""
        return self._call_sync("generateTree", location, tree_type)

    def entities_in_box(self, location: Location, dx: float, dy: float, dz: float) -> list[Entity]:
        """Return entities within a radius of a location."""
        return self._call_sync("getNearbyEntities", location, dx, dy, dz)


    def batch_spawn(self, specs: list[BatchSpawnSpec]) -> list[Entity]:
        """Spawn multiple entities in a single call. Each spec is a dict with 'location' and 'type'."""
        return self._call_sync("batchSpawn", specs)

    def ray_trace(self, start: Location, direction: Any, max_distance: float) -> BlockRayTraceResult | None:
        """Perform a ray trace from an origin along a direction."""
        return self._call_sync("worldRayTrace", start, direction, max_distance)

    def find_entities(self, location: Location, radius: float, predicate: Callable[[Entity], bool] | None = None, entity_type: str | None = None) -> list[Entity]:
        """Find entities near a location, optionally filtered by type and/or predicate."""
        entities = self.entities_near(location, radius)
        if entity_type is not None:
            type_upper = entity_type.upper()
            entities = [e for e in entities if hasattr(e, 'type') and str(e.type).upper() == type_upper]

        if predicate is not None:
            entities = [e for e in entities if predicate(e)]

        return entities

    # --- Async World Edit ---
    def paste_blocks(self, operations: list) -> Any:
        """Apply a batch of block operations in one request.

        Returns the original block states, which ``restore_blocks`` accepts to undo the paste.
        """
        return _connection.call(target="region", method="pasteOperations", args=[self, operations])

    def restore_blocks(self, originals: list) -> Any:
        """Restore block states captured by ``paste_blocks``."""
        return _connection.call(target="region", method="restoreBlocks", args=[self, originals])

    async def fill_over_ticks(self, x1: int, y1: int, z1: int, x2: int, y2: int, z2: int, material: str, blocks_per_tick: int = 256) -> None:
        """Fill a region with a material, spread across ticks to avoid lag."""
        from bridge import server
        coords = []
        for x in range(min(x1, x2), max(x1, x2) + 1):
            for y in range(min(y1, y2), max(y1, y2) + 1):
                for z in range(min(z1, z2), max(z1, z2) + 1):
                    coords.append((x, y, z))

        for i in range(0, len(coords), blocks_per_tick):
            batch = coords[i:i + blocks_per_tick]
            for x, y, z in batch:
                block = Block(world=self, x=x, y=y, z=z)
                block.set_type(material)

            if i + blocks_per_tick < len(coords):
                await server.after(1)

    async def replace_over_ticks(self, x1: int, y1: int, z1: int, x2: int, y2: int, z2: int, from_material: str, to_material: str, blocks_per_tick: int = 256) -> None:
        """Replace blocks of one material with another, spread across ticks."""
        from bridge import server
        from_upper = from_material.upper()
        coords = []
        for x in range(min(x1, x2), max(x1, x2) + 1):
            for y in range(min(y1, y2), max(y1, y2) + 1):
                for z in range(min(z1, z2), max(z1, z2) + 1):
                    coords.append((x, y, z))

        for i in range(0, len(coords), blocks_per_tick):
            batch = coords[i:i + blocks_per_tick]
            for x, y, z in batch:
                block = Block(world=self, x=x, y=y, z=z)
                if str(block.type).upper() == from_upper:
                    block.set_type(to_material)

            if i + blocks_per_tick < len(coords):
                await server.after(1)

class Firework:
    """Launch fireworks with custom effects."""

    @staticmethod
    def launch(location: Location, effects: list[FireworkEffect | FireworkEffectData] | None = None, power: int = 1) -> BridgeCall:
        """Launch the firework."""
        world = location.world
        if isinstance(world, str):
            world = World(name=world)

        if world is None:
            raise BridgeError("Location must have a world to launch a firework")

        effect_list = []
        if effects:
            for e in effects:
                if isinstance(e, FireworkEffect):
                    effect_list.append(e._to_dict())
                elif isinstance(e, dict):
                    effect_list.append(e)

        return world._call("spawnFirework", location, power=power, effects=effect_list)

class FireworkEffect:
    """Builder for firework effects."""

    def __init__(self, shape: str = "BALL") -> None:
        """Initialise a new FireworkEffect."""
        self._type = shape.upper()
        self._colors = []
        self._fade_colors = []
        self._flicker = False
        self._trail = False

    def colors(self, *colors: Any) -> FireworkEffect:
        """Return the effect colours."""
        self._colors = list(colors)
        return self

    def fade(self, *colors: Any) -> FireworkEffect:
        """Return the fade colours."""
        self._fade_colors = list(colors)
        return self

    def flicker(self, value: bool = True) -> FireworkEffect:
        """Set whether the effect flickers."""
        self._flicker = value
        return self

    def trail(self, value: bool = True) -> FireworkEffect:
        """Set whether the effect has a trail."""
        self._trail = value
        return self

    def _to_dict(self) -> dict[str, Any]:
        """Serialize the effect to a dictionary."""
        d: dict[str, Any] = {"type": self._type}
        if self._colors:
            d["colors"] = [self._serialize_color(c) for c in self._colors]

        if self._fade_colors:
            d["fade_colors"] = [self._serialize_color(c) for c in self._fade_colors]

        if self._flicker:
            d["flicker"] = True

        if self._trail:
            d["trail"] = True

        return d

    @staticmethod
    def _serialize_color(c: Any) -> Any:
        """Serialize a colour value to a bridge-compatible format."""
        if isinstance(c, (list, tuple)) and len(c) >= 3:
            return list(c)

        return c

class Effect(ProxyBase):
    """Active potion effect."""
    @classmethod
    def apply(cls, player: Player, effect_type: Optional[EffectType | str] = None, duration: int = 0, amplifier: int = 0, ambient: bool = False, particles: bool = True, icon: bool = True) -> Any:
        """Apply the effect."""
        effect = Effect(effect_type, duration, amplifier, ambient, particles, icon)
        return player.add_effect(effect)

    def __init__(self, effect_type: Optional[EffectType | str] = None, duration: int = 0, amplifier: int = 0, ambient: bool = False, particles: bool = True, icon: bool = True, handle: Optional[int] = None, type_name: Optional[str] = None, fields: Optional[Dict[str, Any]] = None, target: Optional[str] = None) -> None:
        """Initialise a new Effect."""
        if handle is None and fields is None and effect_type is not None:
            if isinstance(effect_type, str):
                effect_type = EffectType.from_name(effect_type.upper())

            fields = {
                "type": effect_type,
                "duration": int(duration),
                "amplifier": int(amplifier),
                "ambient": bool(ambient),
                "particles": bool(particles),
                "icon": bool(icon),
            }
            super().__init__(handle=None, type_name=type_name, fields=fields, target=target)
        else:
            super().__init__(handle=handle, type_name=type_name, fields=fields, target=target)

    @property
    def type(self) -> Any:
        """The type value."""
        return self.fields.get("type")

    @property
    def duration(self) -> int:
        """The duration value."""
        return int(self.fields.get("duration") or 0)

    @property
    def amplifier(self) -> int:
        """The amplifier value."""
        return int(self.fields.get("amplifier") or 0)

    @property
    def ambient(self) -> bool:
        """The ambient value."""
        return bool(self.fields.get("ambient"))

    @property
    def particles(self) -> bool:
        """The particles value."""
        return bool(self.fields.get("particles", True))

    @property
    def icon(self) -> bool:
        """The icon value."""
        return bool(self.fields.get("icon", True))

    def with_duration(self, duration: int) -> Effect:
        """Return a copy with the given duration in ticks. Local and synchronous."""
        return Effect(self.type, duration, self.amplifier, self.ambient, self.particles, self.icon)

    def with_amplifier(self, amplifier: int) -> Effect:
        """Return a copy with the given amplifier level. Local and synchronous."""
        return Effect(self.type, self.duration, amplifier, self.ambient, self.particles, self.icon)

class Attribute(ProxyBase):
    """Attribute instance for a living entity."""
    @classmethod
    def apply(cls, player: Player, attribute_type: AttributeType | str, base_value: float) -> Any:
        """Apply the effect."""
        if isinstance(attribute_type, str):
            attribute_type = AttributeType.from_name(attribute_type.upper())

        attr = player._call_sync("getAttribute", attribute_type)
        if attr is None:
            return None

        attr.base_value = base_value
        return None

    @property
    def attribute_type(self) -> Any:
        """The attribute type value."""
        return self._call_sync("getAttribute")

    @property
    def value(self) -> Any:
        """The value value."""
        return self._call_sync("getValue")

    @property
    def base_value(self) -> Any:
        """The base value value."""
        return self._call_sync("getBaseValue")

    @base_value.setter
    def base_value(self, value: float) -> None:
        """Set the base value value."""
        self._call_sync("setBaseValue", value)

class Dimension(ProxyBase):
    """Dimension wrapper."""
    def __init__(self, name: Optional[str] = None, **kwargs: Any) -> None:
        """Initialise a new Dimension."""
        if name is not None and "fields" not in kwargs and "handle" not in kwargs:
            fields = {"name": name}
            super().__init__(fields=fields)
        else:
            super().__init__(**kwargs)

    @property
    def name(self) -> Optional[str]:
        """The name value."""
        return self.fields.get("name")

class Location(ProxyBase):
    """Location in a world with yaw and pitch."""
    def __init__(self, x: float = 0.0, y: float = 0.0, z: float = 0.0, world: Optional[World | str] = None, yaw: float = 0.0, pitch: float = 0.0, handle: Optional[int] = None, type_name: Optional[str] = None, fields: Optional[Dict[str, Any]] = None, target: Optional[str] = None) -> None:
        """Initialise a new Location."""
        if handle is None and fields is None and target is None:
            if isinstance(world, str):
                world = World(name=world)

            fields = {"x": float(x), "y": float(y), "z": float(z), "yaw": float(yaw), "pitch": float(pitch)}
            if world is not None:
                fields["world"] = world

            super().__init__(handle=None, type_name=type_name, fields=fields, target=target)
        else:
            super().__init__(handle=handle, type_name=type_name, fields=fields, target=target)

    @property
    def x(self) -> float:
        """The x value."""
        return self.fields.get("x", 0.0)

    @property
    def y(self) -> float:
        """The y value."""
        return self.fields.get("y", 0.0)

    @property
    def z(self) -> float:
        """The z value."""
        return self.fields.get("z", 0.0)

    @property
    def yaw(self) -> float:
        """The yaw value."""
        return self.fields.get("yaw", 0.0)

    @property
    def pitch(self) -> float:
        """The pitch value."""
        return self.fields.get("pitch", 0.0)

    @property
    def world(self) -> Any:
        """The world value."""
        return self.fields.get("world")

    def add(self, x: float, y: float, z: float) -> Location:
        """Add another vector or scalar to this vector."""
        return Location(self.x + x, self.y + y, self.z + z, self.world, self.yaw, self.pitch)

    def clone(self) -> Location:
        """Create a copy."""
        return Location(self.x, self.y, self.z, self.world, self.yaw, self.pitch)

    def distance(self, other: Location) -> float:
        """Return the distance to another vector."""
        dx = self.x - other.x
        dy = self.y - other.y
        dz = self.z - other.z
        return (dx * dx + dy * dy + dz * dz) ** 0.5

    def distance_squared(self, other: Location) -> float:
        """Return the squared distance to another vector."""
        dx = self.x - other.x
        dy = self.y - other.y
        dz = self.z - other.z
        return dx * dx + dy * dy + dz * dz

    def __getitem__(self, index: int) -> float:
        """Get an item by key or index."""
        return (self.x, self.y, self.z)[index]

    def __add__(self, other: Any) -> Any:
        """Add two values."""
        if isinstance(other, Location):
            return Location(self.x + other.x, self.y + other.y, self.z + other.z, self.world, self.yaw, self.pitch)

        if isinstance(other, Vector):
            return Location(self.x + other.x, self.y + other.y, self.z + other.z, self.world, self.yaw, self.pitch)

        return NotImplemented

    def __sub__(self, other: Any) -> Any:
        """Subtract two values."""
        if isinstance(other, Location):
            return Location(self.x - other.x, self.y - other.y, self.z - other.z, self.world, self.yaw, self.pitch)

        if isinstance(other, Vector):
            return Location(self.x - other.x, self.y - other.y, self.z - other.z, self.world, self.yaw, self.pitch)

        return NotImplemented

    def __mul__(self, scalar: Any) -> Any:
        """Multiply two values."""
        if isinstance(scalar, (int, float)):
            return Location(self.x * scalar, self.y * scalar, self.z * scalar, self.world, self.yaw, self.pitch)

        return NotImplemented

    def __truediv__(self, scalar: Any) -> Any:
        """Divide the vector by a scalar."""
        if isinstance(scalar, (int, float)):
            return Location(self.x / scalar, self.y / scalar, self.z / scalar, self.world, self.yaw, self.pitch)

        return NotImplemented

    def normalize(self) -> Location:
        """Return a unit vector in the same direction."""
        length = (self.x ** 2 + self.y ** 2 + self.z ** 2) ** 0.5
        if length == 0:
            return self.clone()

        return Location(self.x / length, self.y / length, self.z / length, self.world, self.yaw, self.pitch)

    def midpoint(self, other: Location) -> Location:
        """Return the midpoint between this vector and another."""
        return Location((self.x + other.x) / 2, (self.y + other.y) / 2, (self.z + other.z) / 2, self.world, self.yaw, self.pitch)

    def __iter__(self) -> Any:
        """Iterate over items."""
        yield self.x
        yield self.y
        yield self.z

    def __len__(self) -> int:
        """Return the length."""
        return 3

class Block(ProxyBase):
    """Block in the world."""
    @classmethod
    def create(cls, location: Location, material: Material | str) -> Block:
        """Create a new instance."""
        world = location.world
        if isinstance(world, str):
            world = World(name=world)

        if world is None:
            raise BridgeError("Location must have a world to create a block")

        block = Block(world=world, x=int(location.x), y=int(location.y), z=int(location.z), material=material)
        block.set_type(material)
        return block

    def __init__(self, world: Optional[World | str] = None, x: Optional[int] = None, y: Optional[int] = None, z: Optional[int] = None, material: Optional[Material | str] = None, handle: Optional[int] = None, type_name: Optional[str] = None, fields: Optional[Dict[str, Any]] = None, target: Optional[str] = None) -> None:
        """Initialise a new Block."""
        if handle is None and fields is None and world is not None and x is not None and y is not None and z is not None:
            if isinstance(world, str):
                world = World(name=world)
                world_name = world.fields.get("name")
            else:
                world_name = world.fields.get("name")

            fields = {"x": int(x), "y": int(y), "z": int(z), "world": world}
            if material is not None:
                if isinstance(material, str):
                    material = Material.from_name(material.upper())

                fields["type"] = material

            ref_id = f"{world_name}:{int(x)}:{int(y)}:{int(z)}" if world_name is not None else None
            super().__init__(handle=None, type_name=type_name, fields=fields, target="ref", ref_type="block", ref_id=ref_id)
        else:
            super().__init__(handle=handle, type_name=type_name, fields=fields, target=target)

    def break_naturally(self) -> Any:
        """Break the block as if mined by a player."""
        return self._call("breakNaturally")

    @property
    def is_solid(self) -> Any:
        """The is solid value."""
        return self._call_sync("isSolid")

    @property
    def data(self) -> Any:
        """The data value."""
        return self._call_sync("getBlockData")

    @data.setter
    def data(self, data: Any) -> None:
        """Set the data value."""
        self._call_sync("setBlockData", data)

    @property
    def light_level(self) -> Any:
        """The light level value."""
        return self._call_sync("getLightLevel")

    @property
    def biome(self) -> Any:
        """The biome value."""
        return self._call_sync("getBiome")

    @biome.setter
    def biome(self, biome: Biome) -> None:
        """Set the biome value."""
        self._call_sync("setBiome", biome)

    @property
    def inventory(self) -> Any:
        """The inventory value."""
        return self._call_sync("getInventory")

    @property
    def is_container(self) -> bool:
        """The is container value."""
        return self._call_sync("isContainer")

    @property
    def state_type(self) -> str:
        """The state type value."""
        return self._call_sync("getStateType")

    @property
    def sign_lines(self) -> list[str]:
        """The sign lines value."""
        return self._call_sync("getSignLines")

    @sign_lines.setter
    def sign_lines(self, lines: list[str]) -> None:
        """Set the sign lines value."""
        self._call_sync("setSignLines", lines)

    @property
    def sign_back_lines(self) -> list[str]:
        """The sign back lines value."""
        return self._call_sync("getSignBackLines")

    @sign_back_lines.setter
    def sign_back_lines(self, lines: list[str]) -> None:
        """Set the sign back lines value."""
        self._call_sync("setSignBackLines", lines)

    def set_sign_line(self, index: int, text: str) -> Any:
        """Set the sign line."""
        return self._call("setSignLine", index, text)

    def set_sign_back_line(self, index: int, text: str) -> Any:
        """Set the sign back line."""
        return self._call("setSignBackLine", index, text)

    @property
    def is_sign_glowing(self) -> bool:
        """The is sign glowing value."""
        return self._call_sync("isSignGlowing")

    @is_sign_glowing.setter
    def is_sign_glowing(self, glowing: bool) -> None:
        """Set the is sign glowing value."""
        self._call_sync("setSignGlowing", glowing)

    @property
    def furnace_burn_time(self) -> int:
        """The furnace burn time value."""
        return self._call_sync("getFurnaceBurnTime")

    @furnace_burn_time.setter
    def furnace_burn_time(self, ticks: int) -> None:
        """Set the furnace burn time value."""
        self._call_sync("setFurnaceBurnTime", ticks)

    @property
    def furnace_cook_time(self) -> int:
        """The furnace cook time value."""
        return self._call_sync("getFurnaceCookTime")

    @furnace_cook_time.setter
    def furnace_cook_time(self, ticks: int) -> None:
        """Set the furnace cook time value."""
        self._call_sync("setFurnaceCookTime", ticks)

    @property
    def furnace_cook_time_total(self) -> int:
        """The furnace cook time total value."""
        return self._call_sync("getFurnaceCookTimeTotal")

    @property
    def x(self) -> int:
        """The x value."""
        return self.fields.get("x", 0)

    @property
    def y(self) -> int:
        """The y value."""
        return self.fields.get("y", 0)

    @property
    def z(self) -> int:
        """The z value."""
        return self.fields.get("z", 0)

    @property
    def location(self) -> Any:
        """The location value."""
        return Location(self.x, self.y, self.z, self.world)

    @property
    def type(self) -> Any:
        """The type value."""
        return self._call_sync("getType")

    @type.setter
    def type(self, material: Material | str) -> None:
        """Set the block's material synchronously; the value is applied before the next line runs."""
        self._call_sync("setType", material)

    @property
    def world(self) -> Any:
        """The world value."""
        return self.fields.get("world")

    @property
    def hardness(self) -> float:
        """The hardness value."""
        return self._call_sync("getHardness")

    @property
    def blast_resistance(self) -> float:
        """The blast resistance value."""
        return self._call_sync("getBlastResistance")

    @property
    def is_passable(self) -> bool:
        """The is passable value."""
        return self._call_sync("isPassable")

    @property
    def is_liquid(self) -> bool:
        """The is liquid value."""
        return self._call_sync("isLiquid")

    def get_drops(self, tool: Item | None = None) -> list[Item]:
        """Return the items this block would drop."""
        if tool is not None:
            return self._call_sync("getDrops", tool)

        return self._call_sync("getDrops")

    @property
    def drops(self) -> list[Item]:
        """The drops value."""
        return self.get_drops()

    # --- PersistentDataContainer ---
    @property
    def persistent_data(self) -> dict[str, str]:
        """Return the block's persistent data as a dictionary."""
        return self._call_sync("getBlockPDC")

    def get_persistent_data(self) -> dict[str, str]:
        """Compatibility method; prefer the ``persistent_data`` property."""
        return self.persistent_data

    def set_persistent_data(self, key: NamespacedKey | str, value: str) -> BridgeCall:
        """Set the persistent data."""
        return self._call("setBlockPDC", key, value)

    def remove_persistent_data(self, key: NamespacedKey | str) -> BridgeCall:
        """Remove a persistent data key."""
        return self._call("removeBlockPDC", key)

    def get_persistent_data_value(
        self, key: NamespacedKey | str, value_type: PDCType[_PDCValueT]
    ) -> _PDCValueT | None:
        """Read a persistent value using an explicit Bukkit primitive type."""
        if not isinstance(value_type, PDCType):
            raise TypeError("value_type must be a PDCType")
        return self._call_sync("getBlockPDCValue", key, value_type.name)

    def set_persistent_data_value(
        self, key: NamespacedKey | str, value_type: PDCType[_PDCValueT], value: _PDCValueT
    ) -> BridgeCall:
        """Write a persistent value using an explicit Bukkit primitive type."""
        if not isinstance(value_type, PDCType):
            raise TypeError("value_type must be a PDCType")
        return self._call("setBlockPDCValue", key, value_type.name, value)

    def has_persistent_data_value(
        self, key: NamespacedKey | str, value_type: PDCType[Any]
    ) -> bool:
        """Check whether a key is stored using the requested primitive type."""
        if not isinstance(value_type, PDCType):
            raise TypeError("value_type must be a PDCType")
        return self._call_sync("hasBlockPDCValue", key, value_type.name)

class BlockSnapshot:
    """Capture and restore a region of blocks.

    Example::
        snap = BlockSnapshot.capture(world, 0, 60, 0, 10, 70, 10)
        # ... modify blocks ...
        await snap.restore()  # restore original blocks
    """

    def __init__(self, world: World, blocks: list[BlockSnapshotEntry]) -> None:
        """Initialise a new BlockSnapshot."""
        self._world = world
        self._blocks = blocks

    @classmethod
    def capture(cls, world: World, x1: int, y1: int, z1: int, x2: int, y2: int, z2: int) -> BlockSnapshot:
        """Capture and return the current scoreboard state."""
        blocks = []
        for x in range(min(x1, x2), max(x1, x2) + 1):
            for y in range(min(y1, y2), max(y1, y2) + 1):
                for z in range(min(z1, z2), max(z1, z2) + 1):
                    block = Block(world=world, x=x, y=y, z=z)
                    blocks.append({"x": x, "y": y, "z": z, "type": block.type})

        return cls(world, blocks)

    async def restore(self, blocks_per_tick: int = 256) -> None:
        """Restore captured blocks, spread across ticks."""
        from bridge import server
        for i in range(0, len(self._blocks), blocks_per_tick):
            batch = self._blocks[i:i + blocks_per_tick]
            for data in batch:
                block = Block(world=self._world, x=data["x"], y=data["y"], z=data["z"])
                block.set_type(data["type"])

            if i + blocks_per_tick < len(self._blocks):
                await server.after(1)

    @property
    def blocks(self) -> list[BlockSnapshotEntry]:
        """The blocks value."""
        return list(self._blocks)

    def __len__(self) -> int:
        """Return the length."""
        return len(self._blocks)

class Chunk(ProxyBase):
    """Chunk of a world (loadable/unloadable)."""
    def __init__(self, world: Optional[World | str] = None, x: Optional[int] = None, z: Optional[int] = None, handle: Optional[int] = None, type_name: Optional[str] = None, fields: Optional[Dict[str, Any]] = None, target: Optional[str] = None) -> None:
        """Initialise a new Chunk."""
        if handle is None and fields is None and world is not None and x is not None and z is not None:
            if isinstance(world, str):
                world = World(name=world)
                world_name = world.fields.get("name")
            else:
                world_name = world.fields.get("name")

            fields = {"x": int(x), "z": int(z), "world": world}
            ref_id = f"{world_name}:{int(x)}:{int(z)}" if world_name is not None else None
            super().__init__(handle=None, type_name=type_name, fields=fields, target="ref", ref_type="chunk", ref_id=ref_id)
        else:
            super().__init__(handle=handle, type_name=type_name, fields=fields, target=target)

    def get_persistent_data_value(self, key: NamespacedKey | str, value_type: PDCType[_PDCValueT]) -> _PDCValueT | None:
        if not isinstance(value_type, PDCType):
            raise TypeError("value_type must be a PDCType")
        return self._call_sync("getChunkPDCValue", key, value_type.name)

    def set_persistent_data_value(self, key: NamespacedKey | str, value_type: PDCType[_PDCValueT], value: _PDCValueT) -> BridgeCall:
        if not isinstance(value_type, PDCType):
            raise TypeError("value_type must be a PDCType")
        return self._call("setChunkPDCValue", key, value_type.name, value)

    def has_persistent_data_value(self, key: NamespacedKey | str, value_type: PDCType[Any]) -> bool:
        if not isinstance(value_type, PDCType):
            raise TypeError("value_type must be a PDCType")
        return self._call_sync("hasChunkPDCValue", key, value_type.name)

    @property
    def x(self) -> int:
        """The x value."""
        return self.fields.get("x", 0)

    @property
    def z(self) -> int:
        """The z value."""
        return self.fields.get("z", 0)

    @property
    def world(self) -> Any:
        """The world value."""
        return self.fields.get("world")

    def load(self) -> Any:
        """Load the data."""
        return self._call("load")

    def unload(self) -> Any:
        """Unload this chunk from memory."""
        return self._call("unload")

    @property
    def is_loaded(self) -> Any:
        """The is loaded value."""
        return self._call_sync("isLoaded")

    @property
    def is_force_loaded(self) -> bool:
        """Whether the server keeps this chunk loaded without nearby players."""
        return self._call_sync("isForceLoaded")

    def set_force_loaded(self, force_loaded: bool) -> BridgeCall:
        """Force-load or release this chunk."""
        return self._call("setForceLoaded", force_loaded)

    @property
    def inhabited_time(self) -> int:
        """The number of ticks this chunk has been inhabited."""
        return self._call_sync("getInhabitedTime")

    def set_inhabited_time(self, ticks: int) -> BridgeCall:
        """Set the number of ticks this chunk has been inhabited."""
        return self._call("setInhabitedTime", ticks)

    @property
    def entities(self) -> list[Entity]:
        """Entities currently present in this chunk."""
        return self._call_sync("getEntities")

class Inventory(ProxyBase):
    """Inventory. Can belong to an entity or block entity, or exist as a standalone open inventory screen."""
    def __init__(self, size: int = 9, title: str = "", contents: Optional[List[Item | None]] = None, handle: Optional[int] = None, type_name: Optional[str] = None, fields: Optional[Dict[str, Any]] = None, target: Optional[str] = None, ref_type: Optional[str] = None, ref_id: Optional[str] = None) -> None:
        """Initialise a new Inventory."""
        if handle is None and fields is None and ref_type is None and ref_id is None:
            fields = {"size": int(size), "title": str(title)}
            if contents is not None:
                fields["contents"] = list(contents)

            super().__init__(handle=None, type_name=type_name, fields=fields, target=target)
        elif handle is None and ref_type is not None and ref_id is not None:
            super().__init__(handle=None, type_name=type_name, fields=fields, target="ref", ref_type=ref_type, ref_id=ref_id)
        else:
            super().__init__(handle=handle, type_name=type_name, fields=fields, target=target)

    def open(self, player: Player) -> BridgeCall:
        """Open the inventory."""
        return player._call("openInventory", self)

    def add_item(self, item: Item) -> BridgeCall | None:
        """Add a item."""
        if self._handle is None:
            contents = list(self.fields.get("contents") or [])
            size = int(self.fields.get("size") or len(contents) or 0)
            if size <= 0:
                size = len(contents) or 9

            while len(contents) < size:
                contents.append(None)

            for idx, slot in enumerate(contents):
                if slot is None:
                    contents[idx] = item
                    self.fields["contents"] = contents
                    return None

            contents.append(item)
            self.fields["contents"] = contents
            return None

        return self._call("addItem", item)

    def set_item(self, slot: int, item: Item | None) -> BridgeCall | None:
        """Set an item in a slot, validating the index before calling Bukkit."""
        if slot < 0:
            raise BridgeError(f"Slot out of range: {slot}")
        if self._handle is None and self._target != "ref":
            if slot >= self.size:
                raise BridgeError(f"Slot out of range: {slot}")
            self[slot] = item
            return None
        return self._call("setItem", slot, item)

    def get_item(self, slot: int) -> BridgeCall | Item | None:
        """Get an item from a slot, returning None when it is outside the inventory."""
        if slot < 0:
            raise BridgeError(f"Slot out of range: {slot}")
        if self._handle is None and self._target != "ref":
            value = self[slot] if slot < self.size else None
            return value
        return self._call("getItem", slot)

    def remove_item(self, item: Item) -> BridgeCall | None:
        """Remove a item."""
        if self._handle is None and self._target != "ref":
            contents = list(self.fields.get("contents") or [])
            for idx, slot in enumerate(contents):
                if slot == item:
                    contents[idx] = None
                    break

            self.fields["contents"] = contents
            return None

        return self._call("removeItem", item)

    def clear(self) -> BridgeCall | None:
        """Clear all items from the inventory."""
        if self._handle is None:
            self.fields["contents"] = []
            return None

        return self._call("clear")

    def close(self, player: Optional[Player] = None) -> BridgeCall:
        """Close the inventory."""
        if player is not None:
            return player._call("closeInventory")

        return self._call("close")

    @property
    def first_empty(self) -> int:
        """The first empty value."""
        if self._handle is None:
            contents = list(self.fields.get("contents") or [])
            size = int(self.fields.get("size") or len(contents) or 0)
            if size <= 0:
                size = len(contents) or 9

            while len(contents) < size:
                contents.append(None)

            for idx, slot in enumerate(contents):
                if slot is None:
                    return idx

            return -1

        return self._call_sync("firstEmpty")

    def __getitem__(self, slot: int) -> Item | None:
        """Return the item in a slot, or ``None`` when the slot is empty or out of range."""
        if slot < 0:
            raise BridgeError(f"Slot out of range: {slot}")
        if self._handle is None:
            contents = list(self.fields.get("contents") or [])
            return contents[slot] if slot < len(contents) else None
        return self._call_sync("getItem", slot)

    def __setitem__(self, slot: int, item: Item | None) -> None:
        """Put an item in a slot. Acknowledged: the slot holds the item when this returns."""
        if slot < 0:
            raise BridgeError(f"Slot out of range: {slot}")
        if self._handle is None:
            contents = list(self.fields.get("contents") or [])
            while len(contents) <= slot:
                contents.append(None)
            contents[slot] = item
            self.fields["contents"] = contents
            return
        self._call_sync("setItem", slot, item)



    def contains(self, material: Material, amount: int = 1) -> BridgeCall | bool:
        """Check if something is contained."""
        if self._handle is None:
            contents = list(self.fields.get("contents") or [])
            count = 0
            for item in contents:
                if item is None:
                    continue

                try:
                    if item.type == material:
                        count += getattr(item, "amount", 1)
                except Exception:
                    pass

            return count >= amount

        return self._call("contains", material, amount)

    @property
    def size(self) -> int:
        """The size value."""
        if self._handle is None:
            return int(self.fields.get("size") or 0)

        return self._call_sync("getSize")

    @property
    def contents(self) -> list[Item | None]:
        """The contents value."""
        if self._handle is None:
            return self.fields.get("contents") or []

        return self._call_sync("getContents")

    @property
    def title(self) -> str:
        """The title value."""
        return self._call_sync("getTitle")

    @property
    def holder(self) -> Any:
        """The holder value."""
        return self._call_sync("getHolder")

    @property
    def viewers(self) -> list[Player]:
        """The viewers value."""
        return self._call_sync("getViewers")

    @property
    def type(self) -> InventoryType:
        """The type value."""
        return self._call_sync("getType")



    def __iter__(self) -> Iterator[Item | None]:
        """Iterate over items."""
        contents = self.contents
        if contents:
            yield from contents

    def __len__(self) -> int:
        """Return the length."""
        return self.size

    async def __aenter__(self) -> Inventory:
        """Enter the async context and acquire the reflect proxy."""
        return self

    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Exit the async context."""
        await self.update()

class Item(ProxyBase):
    """Item (ItemStack) API."""
    @classmethod
    def drop(cls, location: Location, amount: int = 1, material: Material | str | None = None, **kwargs: Any) -> Any:
        """Drop items at a location."""
        world = location.world
        if isinstance(world, str):
            world = World(name=world)

        if world is None:
            raise BridgeError("Location must have a world to drop an item")

        if isinstance(cls, type):
            if material is None:
                raise ValueError("Material must be set when calling as a classmethod.")

            item = Item(material=material, amount=amount, **kwargs)
        else:
            item = cls

        return world._call("dropItem", location, item)

    @classmethod
    def give(cls, player: Player, material: Material | str | None = None, amount: int = 1, **kwargs: Any) -> Any:
        """Give items to a player."""
        if isinstance(cls, type):
            if material is None:
                raise ValueError("Material must be set when calling as a classmethod.")

            item = Item(material=material, amount=amount, **kwargs)
        else:
            item = cls

        return player.inventory.add_item(item)

    def __init__(self, material: Optional[Material | str] = None, amount: int = 1, name: Optional[str] = None, lore: Optional[List[str]] = None, custom_model_data: Optional[int] = None, attributes: Optional[List[Dict[str, Any]]] = None, nbt: Optional[Dict[str, Any]] = None, handle: Optional[int] = None, type_name: Optional[str] = None, fields: Optional[Dict[str, Any]] = None, target: Optional[str] = None) -> None:
        """Initialise a new Item."""
        if handle is None and fields is None and material is not None:
            if isinstance(material, str):
                material = Material.from_name(material.upper())

            fields = {"type": material, "amount": int(amount)}
            if name is not None:
                fields["name"] = str(name)

            if lore is not None:
                fields["lore"] = list(lore)

            if custom_model_data is not None:
                fields["customModelData"] = int(custom_model_data)

            if attributes is not None:
                fields["attributes"] = list(attributes)

            if nbt is not None:
                fields["nbt"] = nbt

            super().__init__(handle=None, type_name=type_name, fields=fields, target=target)
        else:
            super().__init__(handle=handle, type_name=type_name, fields=fields, target=target)

    @property
    def type(self) -> Any:
        """The type value."""
        return self.fields.get("type")

    @property
    def amount(self) -> Any:
        """The amount value."""
        if self._handle is None:
            return int(self.fields.get("amount", 1) or 1)
        return self._call_sync("getAmount")

    @amount.setter
    def amount(self, value: int) -> None:
        """Set the amount value."""
        self._call_sync("setAmount", value)

    @property
    def name(self) -> Any:
        """The name value."""
        if self._handle is None:
            return self.fields.get("name")
        return self._call_sync("getName")

    @name.setter
    def name(self, name: str) -> None:
        """Set the name value."""
        if self._handle is None:
            self.fields["name"] = str(name)
            return self

        self._call_sync("setName", name)


    @property
    def lore(self) -> Any:
        """The lore value."""
        if self._handle is None:
            return list(self.fields.get("lore") or [])
        return self._call_sync("getLore")

    @lore.setter
    def lore(self, lore: List[str]) -> None:
        """Set the lore value."""
        if self._handle is None:
            self.fields["lore"] = list(lore)
            return self

        self._call_sync("setLore", lore)


    @property
    def custom_model_data(self) -> Any:
        """The custom model data value."""
        return self._call_sync("getCustomModelData")

    @custom_model_data.setter
    def custom_model_data(self, value: int) -> None:
        """Set the custom model data value."""
        if self._handle is None:
            self.fields["customModelData"] = int(value)
            return self

        self._call_sync("setCustomModelData", value)

    @property
    def attributes(self) -> Any:
        """The attributes value."""
        return self._call_sync("getAttributes")

    @attributes.setter
    def attributes(self, attributes: List[Dict[str, Any]]) -> None:
        """Set the attributes value."""
        if self._handle is None:
            self.fields["attributes"] = list(attributes)
            return self

        self._call_sync("setAttributes", attributes)

    @property
    def nbt(self) -> Any:
        """The nbt value."""
        return self._call_sync("getNbt")

    @nbt.setter
    def nbt(self, nbt: Dict[str, Any]) -> None:
        """Set the nbt value."""
        if self._handle is None:
            self.fields["nbt"] = nbt
            return self

        self._call_sync("setNbt", nbt)

    def get_persistent_data_value(self, key: NamespacedKey | str, value_type: PDCType[_PDCValueT]) -> _PDCValueT | None:
        """Get a typed persistent data value from this item."""
        if not isinstance(value_type, PDCType):
            raise TypeError("value_type must be a PDCType")
        return self._call_sync("getItemPDCValue", key, value_type.name)

    def set_persistent_data_value(self, key: NamespacedKey | str, value_type: PDCType[_PDCValueT], value: _PDCValueT) -> BridgeCall:
        """Set a typed persistent data value on this item."""
        if not isinstance(value_type, PDCType):
            raise TypeError("value_type must be a PDCType")
        return self._call("setItemPDCValue", key, value_type.name, value)

    def has_persistent_data_value(self, key: NamespacedKey | str, value_type: PDCType[Any]) -> bool:
        """Return whether this item has a typed persistent data value."""
        if not isinstance(value_type, PDCType):
            raise TypeError("value_type must be a PDCType")
        return self._call_sync("hasItemPDCValue", key, value_type.name)

    def clone(self) -> Any:
        """Create a copy."""
        return self._call("clone")

    def is_similar(self, other: Item) -> Any:
        """Check if similar."""
        return self._call("isSimilar", other)

    @property
    def max_stack_size(self) -> Any:
        """The max stack size value."""
        return self._call_sync("getMaxStackSize")

    @property
    def durability(self) -> int:
        """The durability value."""
        return self._call_sync("getDurability")

    @durability.setter
    def durability(self, value: int) -> None:
        """Set the durability value."""
        self._call_sync("setDurability", int(value))

    @property
    def max_durability(self) -> int:
        """The max durability value."""
        return self._call_sync("getMaxDurability")

    @property
    def enchantments(self) -> dict:
        """The enchantments value."""
        return self._call_sync("getEnchantments")

    def add_enchantment(self, enchantment: str, level: int = 1) -> Any:
        """Add a enchantment."""
        return self._call("addEnchantment", enchantment, level)

    def remove_enchantment(self, enchantment: str) -> Any:
        """Remove a enchantment."""
        return self._call("removeEnchantment", enchantment)

    @property
    def item_flags(self) -> list:
        """The item flags value."""
        return self._call_sync("getItemFlags")

    @item_flags.setter
    def item_flags(self, flags: list) -> None:
        """Set the item flags value."""
        self._call_sync("addItemFlags", *flags)

    def add_item_flags(self, *flags: str) -> Any:
        """Add a item flags."""
        return self._call("addItemFlags", *flags)

    def remove_item_flags(self, *flags: str) -> Any:
        """Remove a item flags."""
        return self._call("removeItemFlags", *flags)

    @property
    def is_unbreakable(self) -> bool:
        """The is unbreakable value."""
        return self._call_sync("isUnbreakable")

    @is_unbreakable.setter
    def is_unbreakable(self, value: bool) -> None:
        """Set the is unbreakable value."""
        self._call_sync("setUnbreakable", value)

class ItemBuilder:
    """Fluent builder for Item objects."""

    def __init__(self, material: Any) -> None:
        """Initialise a new ItemBuilder."""
        if isinstance(material, str):
            material = Material.from_name(material.upper())

        self._material = material
        self._amount: int = 1
        self._name: Optional[str] = None
        self._lore: List[str] = []
        self._custom_model_data: Optional[int] = None
        self._attributes: List[Dict[str, Any]] = []
        self._nbt: Optional[Dict[str, Any]] = None
        self._enchantments: Dict[str, int] = {}
        self._unbreakable_flag: bool = False
        self._glow_flag: bool = False
        self._item_flags: List[str] = []

    def amount(self, n: int) -> ItemBuilder:
        """Set the item stack amount."""
        self._amount = int(n)
        return self

    def name(self, n: str) -> ItemBuilder:
        """Set the item display name."""
        self._name = str(n)
        return self

    def lore(self, *lines: str) -> ItemBuilder:
        """Set the item lore lines."""
        self._lore = list(lines)
        return self

    def add_lore(self, line: str) -> ItemBuilder:
        """Add a lore."""
        self._lore.append(str(line))
        return self

    def enchant(self, enchantment: str, level: int = 1) -> ItemBuilder:
        """Enchant the item."""
        self._enchantments[enchantment.lower()] = int(level)
        return self

    def unbreakable(self, value: bool = True) -> ItemBuilder:
        """Set whether the item is unbreakable."""
        self._unbreakable_flag = bool(value)
        return self

    def glow(self, value: bool = True) -> ItemBuilder:
        """Set whether the item should glow."""
        self._glow_flag = bool(value)
        return self

    def custom_model_data(self, value: int) -> ItemBuilder:
        """Set the custom model data value."""
        self._custom_model_data = int(value)
        return self

    def model(self, model: str) -> ItemBuilder:
        """Set the new 1.21.11 `item_model` property.

        `model` should be a resource location string (e.g. "myns:models/item/custom_sword").
        This writes the value into the built item's `item_model` field.
        """
        self._item_model = str(model)
        return self

    def attributes(self, attrs: List[Dict[str, Any]]) -> ItemBuilder:
        """Set item attributes."""
        self._attributes = list(attrs)
        return self

    def add_attribute(self, attribute: str, amount: float, operation: str = "ADD_NUMBER") -> ItemBuilder:
        """Add a attribute."""
        self._attributes.append({"attribute": attribute, "amount": float(amount), "operation": operation})
        return self

    def nbt(self, data: Dict[str, Any]) -> ItemBuilder:
        """Set NBT data on the item."""
        self._nbt = dict(data)
        return self

    def flag(self, *flags: str) -> ItemBuilder:
        """Add an item flag."""
        self._item_flags.extend(str(f).upper() for f in flags)
        return self

    def build(self) -> Item:
        """Build the object."""
        fields: Dict[str, Any] = {"type": self._material, "amount": self._amount}
        if self._name is not None:
            fields["name"] = self._name

        if self._lore:
            fields["lore"] = list(self._lore)

        if self._custom_model_data is not None:
            fields["customModelData"] = self._custom_model_data

        if self._attributes:
            fields["attributes"] = list(self._attributes)

        if self._nbt:
            fields["nbt"] = dict(self._nbt)

        if self._enchantments:
            fields["enchantments"] = dict(self._enchantments)

        if self._unbreakable_flag:
            fields["unbreakable"] = True

        if self._glow_flag:
            fields["glow"] = True

        if self._item_flags:
            fields["item_flags"] = list(self._item_flags)

        if getattr(self, "_item_model", None) is not None:
            fields["item_model"] = self._item_model

        return Item(handle=None, fields=fields)

    @classmethod
    def from_item(cls, item: Item) -> ItemBuilder:
        """Create a builder from an existing item."""
        builder = cls(item.type)
        builder._amount = item.fields.get("amount", 1) if hasattr(item, "fields") else 1
        builder._name = item.fields.get("name") if hasattr(item, "fields") else None
        builder._lore = list(item.fields.get("lore") or []) if hasattr(item, "fields") else []
        if hasattr(item, "fields"):
            builder._custom_model_data = item.fields.get("customModelData")
            builder._attributes = list(item.fields.get("attributes") or [])
            builder._nbt = dict(item.fields["nbt"]) if "nbt" in item.fields else None
            builder._enchantments = dict(item.fields.get("enchantments") or {})
            builder._unbreakable_flag = bool(item.fields.get("unbreakable"))
            builder._glow_flag = bool(item.fields.get("glow"))
            builder._item_flags = list(item.fields.get("item_flags") or [])

        return builder

class BookBuilder:
    """Build a written book item.

    Example::
        book = (BookBuilder("My Book", "Author")
                .page("Page 1 content")
                .page("Page 2 content")
                .build())

        player.open_book(book)
    """

    def __init__(self, title: str = "Book", author: str = "Server") -> None:
        """Initialise a new BookBuilder."""
        self._title = title
        self._author = author
        self._pages: list[str] = []

    def title(self, title: str) -> BookBuilder:
        """Set the book title."""
        self._title = title
        return self

    def author(self, author: str) -> BookBuilder:
        """Set the book author."""
        self._author = author
        return self

    def page(self, content: str) -> BookBuilder:
        """Add a page to the book."""
        self._pages.append(content)
        return self

    def pages(self, *contents: str) -> BookBuilder:
        """Return the list of book pages."""
        self._pages.extend(contents)
        return self

    def build(self) -> Item:
        """Build the object."""
        fields: Dict[str, Any] = {
            "type": Material.from_name("WRITTEN_BOOK"),
            "amount": 1,
            "nbt": {
                "title": self._title,
                "author": self._author,
                "pages": list(self._pages),
            },
        }
        return Item(handle=None, fields=fields)

class Recipe:
    """Register custom crafting and smelting recipes."""

    @staticmethod
    def shaped(key: str, result: Material | str, shape: list, ingredients: dict, amount: int = 1) -> Any:
        """Create a shaped crafting recipe."""
        result_str = result if isinstance(result, str) else result.name
        ing = {k: (v if isinstance(v, str) else v.name) for k, v in ingredients.items()}
        return _connection.call(method="addShapedRecipe", target="server", args=[key, result_str, shape, ing, amount])

    @staticmethod
    def shapeless(key: str, result: Material | str, ingredients: list, amount: int = 1) -> Any:
        """Create a shapeless crafting recipe."""
        result_str = result if isinstance(result, str) else result.name
        ing = [(i if isinstance(i, str) else i.name) for i in ingredients]
        return _connection.call(method="addShapelessRecipe", target="server", args=[key, result_str, ing, amount])

    @staticmethod
    def furnace(key: str, input: Material | str, result: Material | str, experience: float = 0, cook_time: int = 200, amount: int = 1) -> Any:
        """Create a furnace smelting recipe."""
        input_str = input if isinstance(input, str) else input.name
        result_str = result if isinstance(result, str) else result.name
        return _connection.call(method="addFurnaceRecipe", target="server", args=[key, input_str, result_str, experience, cook_time, amount])

    @staticmethod
    def remove(key: str) -> Any:
        """Remove this object."""
        return _connection.call(method="removeRecipe", target="server", args=[key])

class BossBar(ProxyBase):
    """Boss bar API."""
    @classmethod
    def create(cls, title: str, color: Optional[BarColor] = None, style: Optional[BarStyle] = None, players: Optional[List[Player]] = None) -> Any:
        """Create a new boss bar with the given title, colour, and style."""
        if color is None:
            color = BarColor.from_name("PINK")

        if style is None:
            style = BarStyle.from_name("SOLID")

        bar = server._call_sync("createBossBar", title, color, style)
        if players:
            for player in players:
                bar.add_player(player)

        return bar

    def add_player(self, player: Player) -> Any:
        """Add a player."""
        return self._call("addPlayer", player)

    def remove_player(self, player: Player) -> Any:
        """Remove a player."""
        return self._call("removePlayer", player)

    @property
    def title(self) -> Any:
        """The title value."""
        return self._call_sync("getTitle")

    @title.setter
    def title(self, title: str) -> None:
        """Set the title value."""
        self._call_sync("setTitle", title)

    @property
    def progress(self) -> Any:
        """The progress value."""
        return self._call_sync("getProgress")

    @progress.setter
    def progress(self, value: float) -> None:
        """Set the progress value."""
        self._call_sync("setProgress", value)

    @property
    def color(self) -> Any:
        """The color value."""
        return self._call_sync("getColor")

    @color.setter
    def color(self, color: BarColor) -> None:
        """Set the color value."""
        self._call_sync("setColor", color)

    @property
    def style(self) -> Any:
        """The style value."""
        return self._call_sync("getStyle")

    @style.setter
    def style(self, style: BarStyle) -> None:
        """Set the style value."""
        self._call_sync("setStyle", style)

    @property
    def visible(self) -> Any:
        """The visible value."""
        return self._call_sync("isVisible")

    @visible.setter
    def visible(self, value: bool) -> None:
        """Set the visible value."""
        self._call_sync("setVisible", value)

class Scoreboard(ProxyBase):
    """Scoreboard API."""
    @classmethod
    def create(cls) -> Any:
        """Create a new empty scoreboard."""
        manager = server._call_sync("getScoreboardManager")
        return manager._call_sync("getNewScoreboard")

    def register_objective(self, name: str, criteria: str, display_name: str = "") -> Any:
        """Register a new scoreboard objective."""
        if display_name:
            return self._call("registerNewObjective", name, criteria, display_name)

        return self._call("registerNewObjective", name, criteria)

    def get_team(self, name: str) -> Any:
        """Look up a team by name."""
        return self._call_sync("getTeam", name)

    def register_team(self, name: str) -> Any:
        """Register a new scoreboard team."""
        return self._call("registerNewTeam", name)

    def get_objective(self, name: str) -> Any:
        """Look up an objective by name."""
        return self._call_sync("getObjective", name)

    @property
    def objectives(self) -> Any:
        """The objectives value."""
        return self._call_sync("getObjectives")

    @property
    def teams(self) -> Any:
        """The teams value."""
        return self._call_sync("getTeams")

    def clear_slot(self, slot: Any) -> None:
        """Clear the slot."""
        self._call_sync("clearSlot", slot)

class Team(ProxyBase):
    """Team API."""
    @classmethod
    def create(cls, name: str, scoreboard: Optional[Scoreboard] = None) -> Any:
        """Create a new team on the given scoreboard."""
        if scoreboard is None:
            scoreboard = Scoreboard.create()  # type: ignore[assignment]

        return scoreboard.register_team(name)  # type: ignore[union-attr]

    def add_entry(self, entry: str) -> Any:
        """Add a entry."""
        return self._call("addEntry", entry)

    def remove_entry(self, entry: str) -> Any:
        """Remove a entry."""
        return self._call("removeEntry", entry)

    @property
    def prefix(self) -> Any:
        """The team prefix."""
        return self._call_sync("getPrefix")

    @prefix.setter
    def prefix(self, value: str) -> None:
        """Set the the team prefix. Acknowledged: applied when the assignment returns."""
        self._call_sync("setPrefix", value)

    @property
    def suffix(self) -> Any:
        """The team suffix."""
        return self._call_sync("getSuffix")

    @suffix.setter
    def suffix(self, value: str) -> None:
        """Set the the team suffix. Acknowledged: applied when the assignment returns."""
        self._call_sync("setSuffix", value)

    @property
    def color(self) -> Any:
        """The color value."""
        return self._call_sync("getColor")

    @color.setter
    def color(self, color: Any) -> None:
        """Set the color value."""
        self._call_sync("setColor", color)

    @property
    def entries(self) -> Any:
        """The entries value."""
        return self._call_sync("getEntries")

class Objective(ProxyBase):
    """Objective API."""
    @classmethod
    def create(cls, name: str, criteria: str, display_name: str = "", scoreboard: Optional[Scoreboard] = None) -> Any:
        """Create a new scoreboard objective."""
        if scoreboard is None:
            scoreboard = Scoreboard.create()  # type: ignore[assignment]

        return scoreboard.register_objective(name, criteria, display_name)  # type: ignore[union-attr]

    @property
    def display_name(self) -> Any:
        """The objective display name."""
        return self._call_sync("getDisplayName")

    @display_name.setter
    def display_name(self, value: str) -> None:
        """Set the the objective display name. Acknowledged: applied when the assignment returns."""
        self._call_sync("setDisplayName", value)

    def get_score(self, entry: str) -> Any:
        """Return the score."""
        return self._call("getScore", entry)

    @property
    def name(self) -> Any:
        """The name value."""
        if self._handle is None:
            return self.fields.get("name")
        return self._call_sync("getName")

    @property
    def criteria(self) -> Any:
        """The criteria value."""
        return self._call_sync("getCriteria")

    @property
    def display_slot(self) -> Any:
        """The display slot value."""
        return self._call_sync("getDisplaySlot")

    @display_slot.setter
    def display_slot(self, slot: Any) -> None:
        """Set the display slot value."""
        self._call_sync("setDisplaySlot", slot)

class Advancement(ProxyBase):
    """Advancement API."""
    @classmethod
    def grant(cls, player: Player, key: str) -> Any:
        """Grant this advancement to a player."""
        return player._call("grantAdvancement", key)

    @classmethod
    def revoke(cls, player: Player, key: str) -> Any:
        """Revoke this advancement from a player."""
        return player._call("revokeAdvancement", key)

    @property
    def key(self) -> Any:
        """The key value."""
        return self._call_sync("getKey")

class AdvancementProgress(ProxyBase):
    """Advancement progress API."""
    @property
    def is_done(self) -> Any:
        """The is done value."""
        return self._call_sync("isDone")

    def award_criteria(self, name: str) -> Any:
        """Award a specific criterion to a player."""
        return self._call("awardCriteria", name)

    def revoke_criteria(self, name: str) -> Any:
        """Revoke a specific criterion from a player."""
        return self._call("revokeCriteria", name)

    @property
    def remaining_criteria(self) -> Any:
        """The remaining criteria value."""
        return self._call_sync("getRemainingCriteria")

    @property
    def awarded_criteria(self) -> Any:
        """The awarded criteria value."""
        return self._call_sync("getAwardedCriteria")

class Potion(ProxyBase):
    """Potion API (legacy)."""
    @classmethod
    def apply(cls, player: Player, effect_type: Optional[EffectType | str] = None, duration: int = 0, amplifier: int = 0, ambient: bool = False, particles: bool = True, icon: bool = True) -> Any:
        """Apply the effect."""
        return Effect.apply(player, effect_type, duration, amplifier, ambient, particles, icon)

    @property
    def type(self) -> Any:
        """The type value."""
        return self._call_sync("getType")

    @property
    def level(self) -> Any:
        """The level value."""
        return self._call_sync("getLevel")

class Vector(ProxyBase):
    """Basic Vec3."""
    def __init__(self, x: float = 0.0, y: float = 0.0, z: float = 0.0, handle: Optional[int] = None, type_name: Optional[str] = None, fields: Optional[Dict[str, Any]] = None, target: Optional[str] = None) -> None:
        """Initialise a new Vector."""
        if handle is None and fields is None:
            fields = {"x": float(x), "y": float(y), "z": float(z)}
            super().__init__(handle=None, type_name=type_name, fields=fields, target=target)
        else:
            super().__init__(handle=handle, type_name=type_name, fields=fields, target=target)

    @property
    def x(self) -> float:
        """The x value."""
        return self.fields.get("x", 0.0)

    @property
    def y(self) -> float:
        """The y value."""
        return self.fields.get("y", 0.0)

    @property
    def z(self) -> float:
        """The z value."""
        return self.fields.get("z", 0.0)

    def __add__(self, other: Any) -> Any:
        """Add two values."""
        if isinstance(other, Vector):
            return Vector(self.x + other.x, self.y + other.y, self.z + other.z)

        if isinstance(other, (list, tuple)) and len(other) == 3:
            return Vector(self.x + other[0], self.y + other[1], self.z + other[2])

        return NotImplemented

    def __sub__(self, other: Any) -> Any:
        """Subtract two values."""
        if isinstance(other, Vector):
            return Vector(self.x - other.x, self.y - other.y, self.z - other.z)

        if isinstance(other, (list, tuple)) and len(other) == 3:
            return Vector(self.x - other[0], self.y - other[1], self.z - other[2])

        return NotImplemented

    def __mul__(self, other: Any) -> Any:
        """Multiply two values."""
        if isinstance(other, (int, float)):
            return Vector(self.x * other, self.y * other, self.z * other)

        if isinstance(other, Vector):
            return Vector(self.x * other.x, self.y * other.y, self.z * other.z)

        if isinstance(other, (list, tuple)) and len(other) == 3:
            return Vector(self.x * other[0], self.y * other[1], self.z * other[2])

        return NotImplemented

    def __rmul__(self, other: Any) -> Any:
        """Right-multiply the vector by a scalar."""
        return self.__mul__(other)

class ChatFacade(ProxyBase):
    """Chat helper facade."""
    def broadcast(self, message: str) -> BridgeCall:
        """Broadcast a message to all players. Fire-and-forget; awaiting confirms the call was queued."""
        return self._call_ff("broadcast", message)

class TextComponent:
    """Builder for rich text (MiniMessage format).

    Example::
        msg = (TextComponent("Hello ")
               .bold("world")
               .text("! ")
               .color("#ff0000", "Click here")
               .click_url("https://example.com")
               .hover("Tooltip text"))

        player.send_message(str(msg))
    """

    def __init__(self, text: str = "") -> None:
        """Initialise a new TextComponent."""
        self._parts: list[str] = []
        if text:
            self._parts.append(text)

    def text(self, content: str) -> TextComponent:
        """Set the text content."""
        self._parts.append(content)
        return self

    def bold(self, content: str) -> TextComponent:
        """Set the bold style."""
        self._parts.append(f"<bold>{content}</bold>")
        return self

    def italic(self, content: str) -> TextComponent:
        """Set the italic style."""
        self._parts.append(f"<italic>{content}</italic>")
        return self

    def underlined(self, content: str) -> TextComponent:
        """Set the underlined style."""
        self._parts.append(f"<underlined>{content}</underlined>")
        return self

    def strikethrough(self, content: str) -> TextComponent:
        """Set the strikethrough style."""
        self._parts.append(f"<strikethrough>{content}</strikethrough>")
        return self

    def obfuscated(self, content: str) -> TextComponent:
        """Set the obfuscated style."""
        self._parts.append(f"<obfuscated>{content}</obfuscated>")
        return self

    def color(self, color: str, content: str) -> TextComponent:
        """Set the text colour."""
        self._parts.append(f"<color:{color}>{content}</color>")
        return self

    def gradient(self, colors: list[str], content: str) -> TextComponent:
        """Apply a gradient between two colours."""
        cols = ":".join(colors)
        self._parts.append(f"<gradient:{cols}>{content}</gradient>")
        return self

    def click_url(self, url: str, content: str = "") -> TextComponent:
        """Add a click-to-open-URL action."""
        if content:
            self._parts.append(f"<click:open_url:'{url}'>{content}</click>")
        elif self._parts:
            last = self._parts.pop()
            self._parts.append(f"<click:open_url:'{url}'>{last}</click>")

        return self

    def click_command(self, command: str, content: str = "") -> TextComponent:
        """Add a click-to-run-command action."""
        if content:
            self._parts.append(f"<click:run_command:'{command}'>{content}</click>")
        elif self._parts:
            last = self._parts.pop()
            self._parts.append(f"<click:run_command:'{command}'>{last}</click>")

        return self

    def click_suggest(self, command: str, content: str = "") -> TextComponent:
        """Add a click-to-suggest-command action."""
        if content:
            self._parts.append(f"<click:suggest_command:'{command}'>{content}</click>")
        elif self._parts:
            last = self._parts.pop()
            self._parts.append(f"<click:suggest_command:'{command}'>{last}</click>")

        return self

    def click_copy(self, text: str, content: str = "") -> TextComponent:
        """Add a click-to-copy-text action."""
        if content:
            self._parts.append(f"<click:copy_to_clipboard:'{text}'>{content}</click>")
        elif self._parts:
            last = self._parts.pop()
            self._parts.append(f"<click:copy_to_clipboard:'{text}'>{last}</click>")

        return self

    def hover(self, hover_text: str, content: str = "") -> TextComponent:
        """Add hover text."""
        if content:
            self._parts.append(f"<hover:show_text:'{hover_text}'>{content}</hover>")
        elif self._parts:
            last = self._parts.pop()
            self._parts.append(f"<hover:show_text:'{hover_text}'>{last}</hover>")

        return self

    def newline(self) -> TextComponent:
        """Return the newline."""
        self._parts.append("<newline>")
        return self

    def __str__(self) -> str:
        """Return a string representation."""
        return "".join(self._parts)

    def __repr__(self) -> str:
        """Return a string representation."""
        return f"TextComponent({str(self)!r})"

    def __add__(self, other: Any) -> TextComponent:
        """Add two values."""
        result = TextComponent()
        result._parts = self._parts.copy()
        if isinstance(other, TextComponent):
            result._parts.extend(other._parts)
        else:
            result._parts.append(str(other))

        return result

class ReflectFacade(ProxyBase):
    """Reflection helper facade."""
    def clazz(self, name: str) -> Any:
        """Set the Java class to reflect on."""
        return self._call("clazz", name)

# Module-level singleton instances
server = Server(target="server")
chat = ChatFacade(target="chat")
reflect = ReflectFacade(target="reflect")


class Datapack(ProxyBase):
    """Runtime datapack API proxy.

    Use this to register datapack-like definitions at runtime without writing files.
    Methods send JSON-like structures to the Java side for (future) application to
    server registries.
    """

    def __init__(self, target: str = "datapack") -> None:
        """Initialize the instance."""
        super().__init__(target=target)

    def register_model(self, namespace: str, path: str, model_json: Dict[str, Any]) -> Any:
        """Register model."""
        return self._call("registerModel", namespace, path, model_json)

    def register_advancement(self, namespace: str, path: str, advancement_json: Dict[str, Any]) -> Any:
        """Register advancement."""
        return self._call("registerAdvancement", namespace, path, advancement_json)

    def register_predicate(self, namespace: str, path: str, predicate_json: Dict[str, Any]) -> Any:
        """Register predicate."""
        return self._call("registerPredicate", namespace, path, predicate_json)

    def register_worldgen(self, category: str, name: str, json_obj: Dict[str, Any]) -> Any:
        """Register worldgen."""
        return self._call("registerWorldgen", category, name, json_obj)

    def register_tag(self, tag_type: str, name: str, values: List[str], replace: bool = False) -> Any:
        """Register tag."""
        return self._call("registerTag", tag_type, name, values, replace)

    def register_registry_entry(self, namespace: str, registry: str, path: str, entry_json: Dict[str, Any]) -> Any:
        """Register registry entry."""
        return self._call("registerRegistryEntry", namespace, registry, path, entry_json)

    def register_damage_type(self, namespace: str, id: str, json_obj: Dict[str, Any]) -> Any:
        """Register damage type."""
        return self._call("registerDamageType", namespace, id, json_obj)

    def register_chat_type(self, namespace: str, id: str, json_obj: Dict[str, Any]) -> Any:
        """Register chat type."""
        return self._call("registerChatType", namespace, id, json_obj)

    def apply_all(self) -> Any:
        """Request the Java side to apply all registered entries to the server.

        Note: runtime application may be best-effort depending on server capabilities.
        """
        return self._call("applyAll")

