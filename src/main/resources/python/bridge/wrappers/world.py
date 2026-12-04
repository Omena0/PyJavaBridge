from __future__ import annotations
from typing import Any, Callable, Dict, List, Optional

from bridge.wrappers._core import *
from bridge.wrappers.block import Block
from bridge.wrappers.entity import Entity
from bridge.wrappers.location import Location
from bridge.wrappers.player import Player
from bridge.wrappers.vector import Vector
from bridge.wrappers.world_time import WorldTime, _at_time_handlers, _start_at_time_loop
from bridge.types import EffectType, Particle, Sound
from bridge.errors import BridgeError
from bridge.utils import _extract_xyz
from types import SimpleNamespace
from typing import cast

from bridge.wrappers.player import Player
def _get_Block():
    from bridge.wrappers.block import Block
    return Block

def _get_Location():
    from bridge.wrappers.location import Location
    return Location

def _get_WorldTime():
    from bridge.wrappers.world_time import WorldTime
    return WorldTime

class World(ProxyBase):
    """World API."""
    def __init__(self, handle: Optional[int] = None, type_name: Optional[str] = None, fields: Optional[Dict[str, Any]] = None, target: Optional[str] = None, name: Optional[str] = None) -> None:
        """Initialise a new World."""
        if handle is None and name is not None:
            super().__init__(handle=None, type_name=type_name, fields=fields, target="ref", ref_type="world", ref_id=str(name))
            self.fields.setdefault("name", str(name))
        else:
            super().__init__(handle=handle, type_name=type_name, fields=fields, target=target)

    def block_at(self, x: int, y: int, z: int) -> Any:
        """Get the block at the given coordinates."""
        return self._call("getBlockAt", x, y, z)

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
        return _get_WorldTime()(self._call_sync("getTime"))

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
    def players(self) -> Any:
        """The players value."""
        return self._call_sync("getPlayers")

    @property
    def entities(self) -> Any:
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

    def spawn_at_player(self, player: "Player", entity_type: Any, offset: Any = None, **kwargs: Any) -> Any:
        """Spawn an entity at a player's location."""
        loc = player.location
        if offset is not None:
            ox, oy, oz = _extract_xyz(offset)
            loc = _get_Location()(loc.x + ox, loc.y + oy, loc.z + oz, loc.world, loc.yaw, loc.pitch)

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

    def entities_near(self, location: Location, radius: float) -> Any:
        """Get all entities within radius of the location."""
        return self._call_sync("getNearbyEntities", location, float(radius), float(radius), float(radius))

    def blocks_near(self, location: Location, radius: int) -> list:
        """Get all blocks within a cubic radius of the location."""
        blocks = []
        cx, cy, cz = int(location.x), int(location.y), int(location.z)
        for dx in range(-radius, radius + 1):
            for dy in range(-radius, radius + 1):
                for dz in range(-radius, radius + 1):
                    blocks.append(_get_Block()(world=self, x=cx + dx, y=cy + dy, z=cz + dz))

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
    def get_game_rule(self, rule: str) -> Any:
        """Get or set a game rule value."""
        return self._call_sync("getGameRule", rule)

    def set_game_rule(self, rule: str, value: Any) -> Any:
        """Set the game rule."""
        return self._call("setGameRule", rule, value)

    @property
    def game_rules(self) -> dict:
        """The game rules value."""
        return self._call_sync("getGameRules")

    # --- World Border ---
    @property
    def world_border(self) -> dict:
        """The world border value."""
        return self._call_sync("getWorldBorder")

    @world_border.setter
    def world_border(self, settings: dict) -> None:
        """Set the world border value."""
        self._call_sync("setWorldBorder", settings)

    # --- Terrain Queries ---
    def get_highest_block_at(self, x: int, z: int) -> Block:
        """Return the highest non-air block at the given x/z coordinates."""
        data = self._call_sync("getHighestBlockAt", x, z)
        if isinstance(data, dict):
            return _get_Block()(world=self, x=data.get("x", x), y=data.get("y", 0), z=data.get("z", z))

        return data

    def generate_tree(self, location: Location, tree_type: str) -> bool:
        """Generate a tree at the given location."""
        return self._call_sync("generateTree", location, tree_type)

    def entities_in_box(self, location: Location, dx: float, dy: float, dz: float) -> list:
        """Return entities within a radius of a location."""
        return self._call_sync("getNearbyEntities", location, dx, dy, dz)


    def batch_spawn(self, specs: list) -> list:
        """Spawn multiple entities in a single call. Each spec is a dict with 'location' and 'type'."""
        return self._call_sync("batchSpawn", specs)

    def ray_trace(self, start: Location, direction: Any, max_distance: float) -> dict | None:
        """Perform a ray trace from an origin along a direction."""
        return self._call_sync("worldRayTrace", start, direction, max_distance)

    def find_entities(self, location: Location, radius: float, predicate: Any=None, entity_type: str | None = None) -> list:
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
                block = _get_Block()(world=self, x=x, y=y, z=z)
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
                block = _get_Block()(world=self, x=x, y=y, z=z)
                if str(block.type).upper() == from_upper:
                    block.set_type(to_material)

            if i + blocks_per_tick < len(coords):
                await server.after(1)

class Firework:
    """Launch fireworks with custom effects."""

    @staticmethod
    def launch(location: Location, effects: list | None = None, power: int = 1) -> Any:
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
    def apply(cls, player: "Player", effect_type: Optional[EffectType | str] = None, duration: int = 0, amplifier: int = 0, ambient: bool = False, particles: bool = True, icon: bool = True) -> Any:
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

