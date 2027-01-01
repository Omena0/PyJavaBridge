"""PyJavaBridge — Python scripting API for Bukkit/Paper Minecraft servers."""
from __future__ import annotations

from asyncio import gather, as_completed, timeout
from typing import Any, Callable, Dict
import asyncio
import os
import runpy
import sys

# ── stderr print override ─────────────────────────────────────────────
import builtins as _builtins
_print = _builtins.print
def print(*args: object) -> None:
    """Redirect print to stderr so stdout stays reserved for IPC."""
    _print(*args, file=sys.stderr)

# ── Sub-module imports ────────────────────────────────────────────────
from bridge.connection import BridgeConnection, AtomicAbortCount
from bridge.decorators import *
from bridge.wrappers import *
from bridge.helpers import *
from bridge.helpers import ConsolePlayer
from bridge.errors import *
from bridge.types import *
from bridge.api import *

from bridge.types import NamespacedKey, PDCType, async_task

# ── Module-level globals ──────────────────────────────────────────────
_connection: BridgeConnection | None = None
_player_uuid_cache: Dict[str, str] = {}

_background_tasks: set = set()


def spawn(coro: Any) -> None:
    """Run a coroutine in the background and return immediately.

    Use it for fire-and-forget work inside a synchronous method. The coroutine runs on
    the bridge event loop; its result is discarded and its exceptions are logged.
    """
    import asyncio
    import logging

    task = asyncio.ensure_future(coro)
    _background_tasks.add(task)

    def _done(finished: Any) -> None:
        _background_tasks.discard(finished)
        if not finished.cancelled() and finished.exception() is not None:
            logging.getLogger("bridge").error("background task failed", exc_info=finished.exception())

    task.add_done_callback(_done)


def subscribe_event(event_name: str, handler: Callable[[Event], Any]) -> None:
    """Call ``handler`` for every bridge event named ``event_name``.

    Use this for server events that have no typed ``@event`` decorator. The handler receives the raw event payload.
    """
    assert _connection is not None
    _connection.on(event_name, handler)
    _connection.subscribe(event_name, False)

def fire_event(event_name: str, data: dict | None = None) -> None:
    """Fire a custom event that all scripts (including this one) can listen to."""
    assert _connection is not None
    _connection.fire_event(event_name, data)

# ── Bootstrap ─────────────────────────────────────────────────────────
def _bootstrap(script_path: str) -> None:
    """Entry point called by the Java plugin to start a Python script."""
    global _connection, _player_uuid_cache
    if not os.path.isfile(script_path):
        raise RuntimeError(f"Script not found: {script_path}")

    # Create connection
    _connection = BridgeConnection()
    _player_uuid_cache = {}

    # Inject into sub-modules
    from bridge import connection as _conn_mod
    from bridge import wrappers as _wrap_mod
    from bridge import utils as _util_mod
    from bridge import helpers as _help_mod
    from bridge import decorators as _dec_mod
    from bridge import api as _api_mod
    import importlib
    _npc_mod = importlib.import_module("bridge.extensions.npc")
    _client_runtime = importlib.import_module("bridge.client_mod._runtime")
    setattr(_conn_mod, "_connection", _connection)
    _wrap_mod._connection = _connection
    _wrap_mod._player_uuid_cache = _player_uuid_cache
    _util_mod._connection = _connection
    _util_mod._player_uuid_cache = _player_uuid_cache
    _help_mod._connection = _connection
    _dec_mod._connection = _connection
    _api_mod._connection = _connection
    setattr(_npc_mod, "_connection", _connection)
    setattr(_client_runtime, "_connection", _connection)

    # Prime player cache
    from bridge.utils import _prime_player_cache
    try:
        loop = asyncio.get_event_loop()
        loop.run_until_complete(_prime_player_cache())
    except Exception:
        pass

    # Route user ``print`` to stderr for every script and imported module, so
    # stdout remains reserved for the JSON IPC protocol. (The original builtin
    # is captured by decorators._print, so this cannot recurse.)
    _builtins.print = print

    print(f"[PyJavaBridge] Bootstrapping script {script_path}")
    namespace = {
        "__file__": script_path,
        "__name__": "__main__",
        "__builtins__": __builtins__,
    }
    runpy.run_path(script_path, init_globals=namespace)
    _connection.send({"type": "ready"})
    try:
        asyncio.get_event_loop().run_forever()
    except KeyboardInterrupt:
        pass
    finally:
        _connection._stop_reader()

# Explicit star-import surface. Internal modules, implementation helpers, and
# imported standard-library names are intentionally excluded.
__all__ = [
    "ProxyBase",
    "EnumValue",
    "RaycastResult",
    "BridgeCall",
    "BridgeMethod",
    "BridgeError",
    "EntityGoneException",
    "ConnectionError",
    "TimeoutError",
    "AtomicAbortError",
    "PlayerOfflineException",
    "WorldNotLoadedException",
    "ChunkNotLoadedException",
    "InvalidLocationError",
    "InvalidMaterialError",
    "InvalidItemError",
    "MethodNotFoundError",
    "ClassNotFoundError",
    "AccessDeniedError",
    "InvalidEventError",
    "CommandRegistrationError",
    "ConfigError",
    "UnsupportedFormatError",
    "InvalidEnumError",
    "SlotOutOfRangeError",
    "PermissionError",
    "Material",
    "Biome",
    "EffectType",
    "AttributeType",
    "GameMode",
    "Sound",
    "Particle",
    "Difficulty",
    "DamageCause",
    "ItemFlag",
    "EquipmentSlot",
    "MainHand",
    "ChatVisibility",
    "ParticleVisibility",
    "ResourcePackStatus",
    "DyeColor",
    "SpawnReason",
    "EntityCategory",
    "EntityPose",
    "BlockFace",
    "TreeType",
    "WeatherType",
    "WorldType",
    "Action",
    "ChatColor",
    "EventPriority",
    "TeleportCause",
    "InventoryType",
    "Billboard",
    "BarFlag",
    "BarColor",
    "BarStyle",
    "EntityType",
    "Enchantment",
    "Event",
    "WorldTime",
    "Entity",
    "ArmorStand",
    "Villager",
    "ItemFrame",
    "FallingBlock",
    "AreaEffectCloud",
    "OfflinePlayer",
    "PlayerProfile",
    "ProfileProperty",
    "BanEntry",
    "Player",
    "World",
    "Firework",
    "FireworkEffect",
    "Dimension",
    "Location",
    "Block",
    "BlockSnapshot",
    "Chunk",
    "Inventory",
    "Item",
    "ItemBuilder",
    "BookBuilder",
    "Datapack",
    "TextComponent",
    "Effect",
    "Attribute",
    "Potion",
    "Recipe",
    "Vector",
    "BossBar",
    "Scoreboard",
    "Team",
    "Objective",
    "Advancement",
    "AdvancementProgress",
    "ConsolePlayer",
    "Sidebar",
    "Config",
    "State",
    "Cooldown",
    "Hologram",
    "ActionBarDisplay",
    "BossBarDisplay",
    "BlockDisplay",
    "ItemDisplay",
    "MenuItem",
    "Menu",
    "Paginator",
    "AtomicAbortCount",
    "Plugin",
    "PluginManager",
    "Server",
    "ChatFacade",
    "ReflectFacade",
    "fire_event",
    "event",
    "task",
    "command",
    "preserve",
    "on_tick",
    "TickEvent",
    "ScheduledTask",
    "script_send",
    "on_script_message",
    "get_scripts",
    "raycast",
    "server",
    "chat",
    "reflect",
    "spawn",
    "subscribe_event",
    "EventFields",
    "PlayerInput",
    "PlayerSkinParts",
    "PlayerMoveEventFields",
    "PlayerInteractEventFields",
    "EntityDamageEventFields",
    "EntityTargetEventFields",
    "InventoryClickEventFields",
    "CommandFields",
    "CommandContext",
    "NamespacedKey",
    "PDCType",
    "WorldBorderSettings",
    "BlockSnapshotEntry",
    "BatchSpawnSpec",
    "BlockRayTraceResult",
    "MerchantRecipeData",
    "FireworkEffectData",
    "async_task",
]
