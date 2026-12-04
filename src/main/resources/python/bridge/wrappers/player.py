from __future__ import annotations

from typing import Any, Dict, List, Optional
import asyncio
import uuid

from bridge.wrappers._core import *
from bridge.wrappers._core import _cache_get_player_uuid, _cache_set_player_uuid
from bridge.wrappers.location import Location
from bridge.wrappers.scoreboard import Scoreboard
from bridge.wrappers.world import Effect
from bridge.wrappers.entity import Entity
from bridge.wrappers.inventory import Inventory
from bridge.wrappers.item import Item
from bridge.wrappers.server import Server
from bridge.types import BridgeCall, EffectType, Sound
def _get_Inventory():
    from bridge.wrappers.inventory import Inventory
    return Inventory

def _get_Location():
    from bridge.wrappers.location import Location
    return Location

from bridge.wrappers.entity import Entity
from bridge.wrappers.entity import Entity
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

    def send_message(self, message: str) -> None:
        """Send a message."""
        self._call_ff("sendMessage", message)

    def chat(self, message: str) -> None:
        """Send a chat message as this player."""
        self._call_ff("chat", message)

    def kick(self, reason: str = "") -> None:
        """Kick the player."""
        self._call_ff("kick", reason)

    def teleport(self, location: Location) -> None:
        """Teleport to a location."""
        self._invalidate_field("location", "world")
        self._call_ff("teleport", location)

    def give_exp(self, amount: int) -> None:
        """Give experience points."""
        self._invalidate_field("exp", "level")
        self._call_ff("giveExp", amount)

    def add_effect(self, effect: Effect) -> None:
        """Add a effect."""
        self._call_ff("addPotionEffect", effect)

    def remove_effect(self, effect_type: EffectType) -> None:
        """Remove a effect."""
        self._call_ff("removePotionEffect", effect_type)

    @property
    def effects(self) -> Any:
        """The effects value."""
        return self._call_sync("getActivePotionEffects")

    @property
    def scoreboard(self) -> Any:
        """The scoreboard value."""
        return self._call_sync("getScoreboard")


    @scoreboard.setter
    def scoreboard(self, scoreboard: "Scoreboard") -> None:
        """Set the scoreboard."""
        self._call_sync("setScoreboard", scoreboard)
    def has_permission(self, permission: str) -> Any:
        """Check if permission exists."""
        return self._call("hasPermission", permission)

    @property
    def is_op(self) -> Any:
        """The is op value."""
        return self._call_sync("isOp")

    def set_op(self, value: bool) -> None:
        """Set the op."""
        self._call_ff("setOp", value)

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

    def play_sound(self, sound: Sound | str, volume: float = 1.0, pitch: float = 1.0) -> None:
        """Play a sound."""
        if isinstance(sound, str):
            sound = Sound.from_name(sound.upper())

        self._call_ff("playSound", sound, volume, pitch)

    def send_action_bar(self, message: str) -> None:
        """Send a action bar."""
        self._call_ff("sendActionBar", message)

    def close_inventory(self) -> BridgeCall:
        """Close the player's currently open inventory."""
        return self._call("closeInventory")

    def send_title(self, title: str, subtitle: str = "", fade_in: int = 10, stay: int = 70, fade_out: int = 20) -> None:
        """Send a title."""
        self._call_ff("sendTitle", title, subtitle, fade_in, stay, fade_out)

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

    def set_tab_list_header_footer(self, header: str = "", footer: str = "") -> None:
        """Set the tab list header footer."""
        self._call_ff("setTabListHeaderFooter", header, footer)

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

    def set_walk_speed(self, speed: float) -> None:
        """Set the walk speed."""
        self._call_ff("setWalkSpeed", speed)

    def set_fly_speed(self, speed: float) -> None:
        """Set the fly speed."""
        self._call_ff("setFlySpeed", speed)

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
    def set_resource_pack(self, url: str, hash: str = "", prompt: str | None = None, required: bool = False) -> None:
        """Set the resource pack."""
        self._call_ff("setResourcePack", url, hash, required, prompt)

    @property
    def inventory(self) -> Any:
        """The inventory value."""
        if self._handle is None and self._target == "ref":
            ref_id = self._ref_id or self.fields.get("uuid") or self.fields.get("name")
            if ref_id:
                return _get_Inventory()(handle=None, target="ref", ref_type="player_inventory", ref_id=str(ref_id))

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
    def hide_player(self, other: Player) -> None:
        """Hide this player from another player."""
        self._call_ff("hidePlayer", other)

    def show_player(self, other: Player) -> None:
        """Show this player to another player."""
        self._call_ff("showPlayer", other)

    def can_see(self, other: Player) -> bool:
        """Check if this player can see another player."""
        return self._call_sync("canSee", other)

    def open_book(self, item: Item) -> None:
        """Open a written book for the player."""
        self._call_ff("openBook", item)

    def send_block_change(self, location: Location, material: str) -> None:
        """Send a block change."""
        self._call_ff("sendBlockChange", location, material)

    def send_particle(self, particle: str, location: Location, count: int = 1, offset_x: float = 0, offset_y: float = 0, offset_z: float = 0, extra: float = 0) -> None:
        """Send a particle."""
        self._call_ff("sendParticle", particle, location, count, offset_x, offset_y, offset_z, extra)

    def get_cooldown(self, material: str) -> int:
        """Get the remaining cooldown ticks for a material."""
        return self._call_sync("getCooldown", material)

    def set_cooldown(self, material: str, ticks: int) -> None:
        """Set the cooldown."""
        self._call_ff("setCooldown", material, ticks)

    def has_cooldown(self, material: str) -> bool:
        """Check if cooldown exists."""
        return self._call_sync("hasCooldown", material)

    def get_statistic(self, stat: str, material_or_entity: str | None = None) -> int:
        """Get the value of a player statistic."""
        if material_or_entity is not None:
            return self._call_sync("getStatistic", stat, material_or_entity)

        return self._call_sync("getStatistic", stat)

    def set_statistic(self, stat: str, value: int, material_or_entity: str | None = None) -> None:
        """Set the statistic."""
        if material_or_entity is not None:
            self._call_ff("setStatistic", stat, material_or_entity, value)

        self._call_ff("setStatistic", stat, value)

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
            return _get_Location()(fields=data)

        return data

    @bed_spawn_location.setter
    def bed_spawn_location(self, location: Location | None) -> None:
        """Set the bed spawn location value."""
        self._call_sync("setBedSpawnLocation", location)

    @bed_spawn_location.deleter
    def bed_spawn_location(self) -> None:
        """Return the player's bed spawn location."""
        self._call_ff("setBedSpawnLocation", None)

    @property
    def compass_target(self) -> Location:
        """The compass target value."""
        data = self._call_sync("getCompassTarget")
        if isinstance(data, dict):
            return _get_Location()(fields=data)

        return data

    @compass_target.setter
    def compass_target(self, location: Location) -> None:
        """Set the compass target value."""
        self._call_sync("setCompassTarget", location)

    # --- PersistentDataContainer ---
    def get_persistent_data(self) -> dict:
        """Access the persistent data container."""
        return self._call_sync("getPDC")

    def set_persistent_data(self, key: str, value: str) -> None:
        """Set the persistent data."""
        self._call_ff("setPDC", key, value)

    def remove_persistent_data(self, key: str) -> Any:
        """Remove a persistent data."""
        return self._call("removePDC", key)

    def has_persistent_data(self, key: str) -> bool:
        """Check if persistent data exists."""
        return self._call_sync("hasPDC", key)

class OfflinePlayer:
    """Offline player representation - can exist without being online.

    Wraps Bukkit OfflinePlayer for looking up players who are not currently
    online, including their name, UUID, last played time, ban status, etc.
    """

    __slots__ = ("_name", "_uuid", "_fields")

    def __init__(self, name: str | None = None, uuid: str | None = None) -> None:
        """Initialise an OfflinePlayer by name or UUID.

        Args:
            name: Player name to look up.
            uuid: Player UUID to look up.
        """
        self._name = str(name) if name is not None else None
        self._uuid = str(uuid) if uuid is not None else None
        self._fields: dict[str, Any] = {}

    @property
    def name(self) -> str | None:
        """Player name."""
        return self._name

    @property
    def uuid(self) -> str | None:
        """Player UUID."""
        return self._uuid

    @property
    def is_online(self) -> bool:
        """Whether the player is currently online."""
        return _connection.call_sync(method="isOnline", args=[self._name or self._uuid], target="offline_player") if _connection else False

    @property
    def has_played_before(self) -> bool:
        """Whether this player has ever joined the server."""
        return _connection.call_sync(method="hasPlayedBefore", args=[self._name or self._uuid], target="offline_player") if _connection else False

    @property
    def first_played(self) -> int | None:
        """First play timestamp in milliseconds, or None if never played."""
        return _connection.call_sync(method="getFirstPlayed", args=[self._name or self._uuid], target="offline_player") if _connection else None

    @property
    def last_played(self) -> int | None:
        """Last play timestamp in milliseconds, or None if never played."""
        return _connection.call_sync(method="getLastPlayed", args=[self._name or self._uuid], target="offline_player") if _connection else None

    def is_banned(self) -> bool:
        """Whether this player is banned."""
        return _connection.call_sync(method="isBanned", args=[self._name or self._uuid], target="offline_player") if _connection else False

    def ban(self, reason: str | None = None, expiry: int | None = None) -> None:
        """Ban this player.

        Args:
            reason: Optional ban reason.
            expiry: Optional ban expiration in milliseconds from epoch.
        """
        _connection.call(method="ban", args=[self._name or self._uuid, reason, expiry], target="offline_player")

    def unban(self) -> None:
        """Unban this player."""
        _connection.call(method="unban", args=[self._name or self._uuid], target="offline_player")

    def is_whitelisted(self) -> bool:
        """Whether this player is on the whitelist."""
        return _connection.call_sync(method="isWhitelisted", args=[self._name or self._uuid], target="offline_player") if _connection else False

    def set_whitelisted(self, value: bool) -> None:
        """Set whitelist status."""
        _connection.call(method="setWhitelisted", args=[self._name or self._uuid, value], target="offline_player")


class PlayerProfile:
    """Player profile - skin textures and profile properties.

    Wraps Bukkit PlayerProfile for accessing/modifying player skins,
    textures, and profile properties.
    """

    __slots__ = ("_uuid", "_name", "_fields")

    def __init__(self, uuid: str | None = None, name: str | None = None) -> None:
        """Create a PlayerProfile by UUID or name."""
        self._uuid = str(uuid) if uuid is not None else None
        self._name = str(name) if name is not None else None
        self._fields: dict[str, Any] = {}

    @property
    def uuid(self) -> str | None:
        """Player UUID."""
        return self._uuid

    @property
    def name(self) -> str | None:
        """Player name."""
        return self._name

    @property
    def textures(self) -> dict[str, Any]:
        """Skin textures map."""
        return self._fields.get("textures", {})

    @textures.setter
    def textures(self, textures: dict[str, Any]) -> None:
        """Set skin textures."""
        self._fields["textures"] = textures
        _connection.call(method="setTextures", args=[self._uuid or self._name, textures], target="profile")

    @property
    def properties(self) -> dict[str, Any]:
        """Profile properties."""
        return self._fields.get("properties", {})

    @properties.setter
    def properties(self, properties: dict[str, Any]) -> None:
        """Set profile properties."""
        self._fields["properties"] = properties
        _connection.call(method="setProperties", args=[self._uuid or self._name, properties], target="profile")

    def get_property(self, key: str) -> Any:
        """Get a profile property by key."""
        return self._fields.get("properties", {}).get(key)

    def set_property(self, key: str, value: Any) -> None:
        """Set a profile property."""
        self._fields.setdefault("properties", {})[key] = value
        _connection.call(method="setProperty", args=[self._uuid or self._name, key, value], target="profile")

    def remove_property(self, key: str) -> None:
        """Remove a profile property by key."""
        self._fields.get("properties", {}).pop(key, None)
        _connection.call(method="removeProperty", args=[self._uuid or self._name, key], target="profile")


class BanList:
    """Ban list wrapper for managing banned players/IPs."""

    __slots__ = ("_list_type",)

    def __init__(self, list_type: str = "players") -> None:
        """Create a ban list wrapper.

        Args:
            list_type: "players" or "ips".
        """
        self._list_type = list_type

    def is_banned(self, target: str) -> bool:
        """Check if a player or IP is banned."""
        return _connection.call_sync(method="isBanned", args=[self._list_type, target], target="ban_list") if _connection else False

    def add(self, target: str, reason: str | None = None, source: str | None = None, expiry: int | None = None) -> None:
        """Add a ban entry.

        Args:
            target: Player name or IP to ban.
            reason: Optional ban reason.
            source: Optional source of ban.
            expiry: Optional expiration timestamp in milliseconds.
        """
        _connection.call(method="addBan", args=[self._list_type, target, reason, source, expiry], target="ban_list")

    def remove(self, target: str) -> None:
        """Remove a ban entry."""
        _connection.call(method="pardon", args=[self._list_type, target], target="ban_list")

    def get_entry(self, target: str) -> dict[str, Any] | None:
        """Get ban entry details."""
        return _connection.call_sync(method="getBanEntry", args=[self._list_type, target], target="ban_list") if _connection else None

    def entries(self) -> list[dict[str, Any]]:
        """List all ban entries."""
        return _connection.call_sync(method="getEntries", args=[self._list_type], target="ban_list") if _connection else []


class Whitelist:
    """Server whitelist management."""

    __slots__ = ()

    def is_whitelisted(self) -> bool:
        """Whether whitelist is enabled."""
        return _connection.call_sync(method="isWhitelisted", target="whitelist") if _connection else False

    def set_whitelisted(self, value: bool) -> None:
        """Enable or disable whitelist."""
        _connection.call(method="setWhitelisted", args=[value], target="whitelist")

    def is_player_whitelisted(self, player: str | Player) -> bool:
        """Check if a player is whitelisted."""
        name = player if isinstance(player, str) else player.name
        return _connection.call_sync(method="isWhitelisted", args=[name], target="whitelist") if _connection else False

    def add_player(self, player: str | Player) -> None:
        """Add a player to whitelist."""
        name = player if isinstance(player, str) else player.name
        _connection.call(method="addPlayer", args=[name], target="whitelist")

    def remove_player(self, player: str | Player) -> None:
        """Remove a player from whitelist."""
        name = player if isinstance(player, str) else player.name
        _connection.call(method="removePlayer", args=[name], target="whitelist")

    def players(self) -> list[str]:
        """List all whitelisted player names."""
        return _connection.call_sync(method="getPlayers", target="whitelist") if _connection else []

