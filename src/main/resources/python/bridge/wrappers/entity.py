from __future__ import annotations

from bridge.wrappers._core import *
from bridge.wrappers.location import Location
from bridge.wrappers.vector import Vector
from bridge.types import EntityType
from bridge.errors import BridgeError
from typing import Any, Dict, Optional, List
import math

from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from bridge.wrappers.player import Player
    from bridge.wrappers.world import World
    from bridge.wrappers.entity import NPC

_entity_tags: Dict[str, set[str]] = {}
_entity_metadata: Dict[str, dict[str, Any]] = {}

def _get_Player():
    from bridge.wrappers.player import Player
    return Player

def _get_Vector():
    from bridge.wrappers.vector import Vector
    return Vector

def _get_World():
    from bridge.wrappers.world import World
    return World

def _wrap_entity(handle: int, type_name: str | None = None, fields: Optional[Dict[str, Any]] = None) -> Entity:
    """Wrap an entity handle into an Entity instance."""
    if fields is None:
        fields = {}
    return Entity(handle=handle, type_name=type_name, fields=fields)


class Entity(ProxyBase):
    """Base entity proxy."""
    @classmethod
    def spawn(cls, entity_type: EntityType | str, location: Location, **kwargs: Any) -> Any:
        """Spawn the entity."""
        world = location.world
        if isinstance(world, str):
            world = _get_World()(name=world)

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
        except Exception:
            return False

    def teleport(self, location: Location) -> None:
        """Teleport to a location."""
        self._invalidate_field("location", "world")
        self._call_ff("teleport", location)

    def remove(self) -> None:
        """Remove this object."""
        self._call_ff("remove")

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
    def fire_ticks(self) -> Any:
        """The fire ticks value."""
        return self._call_sync("getFireTicks")

    @fire_ticks.setter
    def fire_ticks(self, ticks: int) -> None:
        """Set the fire ticks value."""
        self._call_sync("setFireTicks", ticks)

    def add_passenger(self, entity: Entity) -> None:
        """Add a passenger."""
        self._call_ff("addPassenger", entity)

    def remove_passenger(self, entity: Entity) -> None:
        """Remove a passenger."""
        self._call_ff("removePassenger", entity)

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
        self._call_ff("setCustomName", None)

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
    def type(self) -> Any:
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
        return _get_Vector()(x=x, y=y, z=z)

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
        self._call_ff("setTarget", None)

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

    def stop_pathfinding(self) -> None:
        """Stop the current pathfinding."""
        self._call_ff("stopPathfinding")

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

    def remove_all_goals(self) -> None:
        """Remove all AI goals from this mob."""
        self._call_ff("removeAllGoals")

    def damage(self, amount: float) -> None:
        """Apply damage to the entity."""
        self._call_ff("damage", amount)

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
    def bounding_box(self) -> dict:
        """The bounding box value."""
        return self._call_sync("getBoundingBox")

    @property
    def metadata(self) -> dict:
        """Transient per-entity key/value storage (Python-side only, not persisted)."""
        uid = self.uuid
        if uid not in _entity_metadata:
            _entity_metadata[uid] = {}

        return _entity_metadata[uid]


# ── Living Entity ─────────────────────────────────────────────────────


class LivingEntity(Entity):
    """A living entity with health, damage, and equipment."""

    @property
    def health(self) -> float:
        """The entity's current health."""
        return self._call_sync("getHealth")

    @health.setter
    def health(self, value: float) -> None:
        """Set the entity's health."""
        self._call_sync("setHealth", value)

    @property
    def max_health(self) -> float:
        """The entity's maximum health."""
        return self._call_sync("getMaxHealth")

    @max_health.setter
    def max_health(self, value: float) -> None:
        """Set the entity's maximum health."""
        self._call_sync("setMaxHealth", value)

    @property
    def absorption(self) -> float:
        """The entity's absorption health."""
        return self._call_sync("getAbsorptionAmount")

    @absorption.setter
    def absorption(self, value: float) -> None:
        """Set the entity's absorption health."""
        self._call_sync("setAbsorptionAmount", value)

    @property
    def is_dead(self) -> bool:
        """Whether the entity is dead."""
        return self._call_sync("isDead")

    def damage(self, amount: float, cause: str | None = None) -> Any:
        """Damage the entity by the given amount.

        Args:
            amount: The amount of damage to deal.
            cause: Optional damage cause name.
        """
        if cause is not None:
            return self._call_sync("damage", amount, cause)
        return self._call_sync("damage", amount)

    def heal(self, amount: float) -> Any:
        """Heal the entity by the given amount."""
        return self._call_sync("heal", amount)

    @property
    def is_invulnerable(self) -> bool:
        """Whether the entity is invulnerable to damage."""
        return self._call_sync("isInvulnerable")

    @is_invulnerable.setter
    def is_invulnerable(self, value: bool) -> None:
        """Set whether the entity is invulnerable."""
        self._call_sync("setInvulnerable", value)

    @property
    def no_damage_ticks(self) -> int:
        """Ticks remaining until the entity can take damage again."""
        return self._call_sync("getNoDamageTicks")

    @property
    def fire_ticks(self) -> int:
        """Ticks remaining until the entity stops burning."""
        return self._call_sync("getFireTicks")

    @fire_ticks.setter
    def fire_ticks(self, ticks: int) -> None:
        """Set fire ticks."""
        self._call_sync("setFireTicks", ticks)

    @property
    def max_fire_ticks(self) -> int:
        """Maximum fire ticks."""
        return self._call_sync("getMaxFireTicks")

    @max_fire_ticks.setter
    def max_fire_ticks(self, ticks: int) -> None:
        """Set maximum fire ticks."""
        self._call_sync("setMaxFireTicks", ticks)


# ── Damageable ────────────────────────────────────────────────────────


class Damageable(LivingEntity):
    """An entity that can take damage (LivingEntity with damage API)."""

    def damage(self, amount: float, cause: str | None = None) -> Any:
        """Damage the entity.

        Args:
            amount: Damage amount.
            cause: Optional damage cause.
        """
        return super().damage(amount, cause)


# ── Mob ───────────────────────────────────────────────────────────────


class Mob(LivingEntity):
    """A living entity with AI, target management, and goals."""

    @property
    def target_reason(self) -> str | None:
        """The reason for the current target selection."""
        return self._call_sync("getTargetReason")

    def remove_goal(self, goal_key: str) -> bool:
        """Remove an AI goal by key."""
        return self._call_sync("removeGoal", goal_key)

    def remove_all_goals(self) -> Any:
        """Remove all AI goals."""
        return self._call_sync("removeAllGoals")

    def add_goal(self, key: str, goal: Any, priority: int) -> Any:
        """Add an AI goal with a priority."""
        return self._call_sync("addGoal", key, goal, priority)


# ── Creature ──────────────────────────────────────────────────────────


class Creature(Mob):
    """A creature (living mob that can move around)."""

    pass


# ── Animals ───────────────────────────────────────────────────────────


class Animals(Creature):
    """An animal that can be bred."""

    @property
    def is_baby(self) -> bool:
        """Whether the animal is a baby."""
        return self._call_sync("isBaby")

    @is_baby.setter
    def is_baby(self, value: bool) -> None:
        """Set whether the animal is a baby."""
        self._call_sync("setBaby", value)

    @property
    def age(self) -> int:
        """The animal's age (negative for babies)."""
        return self._call_sync("getAge")

    @age.setter
    def age(self, value: int) -> None:
        """Set the animal's age."""
        self._call_sync("setAge", value)

    def breed(self, partner: Animals) -> Any:
        """Breed with another animal of the same type."""
        return self._call_sync("breed", partner)


# ── Ageable ───────────────────────────────────────────────────────────


class Ageable(LivingEntity):
    """An entity that has an age (baby vs adult)."""

    @property
    def is_baby(self) -> bool:
        """Whether the entity is a baby."""
        return self._call_sync("isBaby")

    @is_baby.setter
    def is_baby(self, value: bool) -> None:
        """Set whether the entity is a baby."""
        self._call_sync("setBaby", value)

    @property
    def age(self) -> int:
        """The entity's age (negative for babies)."""
        return self._call_sync("getAge")

    @age.setter
    def age(self, value: int) -> None:
        """Set the entity's age."""
        self._call_sync("setAge", value)


# ── Tameable ──────────────────────────────────────────────────────────


class Tameable(LivingEntity):
    """An entity that can be tamed by a player."""

    @property
    def is_tamed(self) -> bool:
        """Whether the entity is tamed."""
        return self._call_sync("isTamed")

    @property
    def owner(self) -> Player | None:
        """The entity's owner, if tamed."""
        u = self._call_sync("getOwner")
        if u is None:
            return None
        from bridge.wrappers import Player
        return _get_Player()(handle=u)

    def set_owner(self, player: "Player") -> Any:
        """Set the entity's owner."""
        return self._call_sync("setOwner", player._handle if player else None)

    def tame(self, player: "Player") -> Any:
        """Tame the entity, setting its owner to the player."""
        return self._call_sync("setTamed", True).set_owner(player)


# ── Entity Subtypes ──────────────────────────────────────────────────

