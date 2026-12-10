from typing import Any, Callable, Dict, List, Optional

from bridge.wrappers._core import ProxyBase, _connection
from bridge.types import BarColor, BarStyle, async_task
class Server(ProxyBase):
    """Server-level API."""
    def broadcast(self, message: str) -> None:
        """Broadcast a message to all players. Fire-and-forget; returns immediately."""
        self._call_ff("broadcastMessage", message)

    def execute(self, command: str) -> None:
        """Execute a server command. Fire-and-forget; returns immediately."""
        self._call_ff("execute", command)

    @property
    def players(self) -> Any:
        """The players value."""
        return self._call_sync("getOnlinePlayers")

    def get_player(self, name: str) -> Any:
        """Return the online player with this exact name, or ``None`` when no such player is online."""
        for player in self.players or []:
            if getattr(player, "name", None) == name:
                return player
        return None

    @property
    def worlds(self) -> Any:
        """The worlds value."""
        return self._call_sync("getWorlds")

    def world(self, name: str) -> Any:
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
    def plugin_manager(self) -> Any:
        """The plugin manager value."""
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

