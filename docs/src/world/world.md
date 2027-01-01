---
title: World
subtitle: World API with region utilities, particle shapes, and spawn helpers
---

# World

The `World` class provides access to world properties, blocks, entities, weather, time, and advanced utilities for working with regions, particles, and entity spawning.

---

## Constructor

```python
World(name: str | None = None)
```

Resolve a world by name. You can also get worlds from `server.worlds` or `server.world("name")`.

- **Parameters:**
  - `name` (`str | None`) — The world name (e.g. `"world"`, `"world_nether"`, `"world_the_end"`).

---

## Attributes

### name

- **Type:** `str`

The world name.

### uuid

- **Type:** `str`

The world's unique identifier.

### environment

- **Type:** `any`

The world environment (NORMAL, NETHER, THE_END).

### min_height

- **Type:** `int`

The world's minimum build height.

### max_height

- **Type:** `int`

The world's maximum build height.

### sea_level

- **Type:** `int`

The world's sea level.

### entities

- **Type:** `list[Entity]`

All entities currently in the world, including players, mobs, dropped items, etc.

### players

- **Type:** `list[Player]`

All players currently in this world.

### time

- **Type:** `int`
- **Settable:** `world.time = 6000`

Current world time (0–24000). 0 = dawn, 6000 = noon, 12000 = dusk, 18000 = midnight.

### time

- **Type:** [`WorldTime`](#worldtime-class)

Current world time as a `WorldTime` object with helper properties.

### full_time

- **Type:** `int`
- **Settable:** `world.full_time = 100000`

Absolute world time that is not reset by sleeping.

### difficulty

- **Type:** `Difficulty`
- **Settable:** `world.difficulty = Difficulty.HARD`

World difficulty level.

### spawn_location

- **Type:** `Location`
- **Settable:** `world.spawn_location = location`

The world's spawn location.

### has_storm

- **Type:** `bool`
- **Settable:** `world.has_storm = True`

Whether it is currently raining/snowing.

### is_thundering

- **Type:** `bool`
- **Settable:** `world.is_thundering = True`

Whether there is a thunderstorm.

### weather_duration

- **Type:** `int`
- **Settable:** `world.weather_duration = 6000`

Remaining weather duration in ticks.

### thunder_duration

- **Type:** `int`
- **Settable:** `world.thunder_duration = 6000`

Remaining thunder duration in ticks.

### seed

- **Type:** `int`

The world seed.

### pvp

- **Type:** `bool`
- **Settable:** `world.pvp = False`

Whether PvP is enabled in this world.

### game_rules

- **Type:** `dict[str, bool | int]`

All game rules as a dictionary keyed by game-rule name.

### world_border

- **Type:** `WorldBorderSettings`
- **Settable:** `world.world_border = {"center_x": 0.0, "center_z": 0.0, "size": 1000.0}`

The `WorldBorderSettings` mapping accepts any subset of `center_x`, `center_z`, `size`, `damage_amount`, `damage_buffer`, `warning_distance`, and `warning_time`. The read property returns all of these fields.

Use `world.is_inside_border(location)` to check whether a `Location` falls
inside that world's current border:

```python
if not world.is_inside_border(player.location):
    await player.teleport(world.spawn_location)
```

### `__contains__`

Supports `entity in world` operator:

```python
if player in world:
    player.send_message("You're in this world!")
```

---

## Methods

### Persistent data

World persistent data is stored with the world and supports typed value
descriptors:

```python
await world.set_persistent_data_value(
    NamespacedKey("my_plugin", "season"),
    PDCType.STRING,
    "winter",
)
season = world.get_persistent_data_value(
    NamespacedKey("my_plugin", "season"),
    PDCType.STRING,
)
if world.has_persistent_data_value(NamespacedKey("my_plugin", "season"), PDCType.STRING):
    await world.remove_persistent_data_value(NamespacedKey("my_plugin", "season"))
```

`remove_persistent_data_value(key)` removes the key regardless of its stored
type.

### block_at

```python
block = await world.block_at(x, y, z)
```

Get the block at specific coordinates.

- **Parameters:**
  - `x` (`int`) — X coordinate.
  - `y` (`int`) — Y coordinate.
  - `z` (`int`) — Z coordinate.
- **Returns:** `Awaitable[Block]`

```python
block = await world.block_at(0, 64, 0)
print(block.type)  # Material.GRASS_BLOCK
```

### biome_at

```python
biome = world.biome_at(x, y, z)
```

Read the biome at the given block coordinates.

### set_biome

```python
await world.set_biome(x, y, z, Biome.DESERT)
```

Set the biome at the given block coordinates. A `Biome` value or enum-name
string is accepted.

### chunk_at

```python
chunk = await world.chunk_at(x, z)
```

Get the chunk at chunk coordinates.

- **Parameters:**
  - `x` (`int`) — Chunk X (block X ÷ 16).
  - `z` (`int`) — Chunk Z (block Z ÷ 16).
- **Returns:** `Awaitable[Chunk]`

### is_chunk_generated

```python
generated = world.is_chunk_generated(chunk_x, chunk_z)
```

Check whether the chunk coordinates have been generated without loading the chunk.
The arguments are chunk coordinates, like `chunk_at`, not block coordinates.

### spawn

```python
entity = await world.spawn(location, entity_cls, **kwargs)
```

Spawn an entity at a location.

- **Parameters:**
  - `location` (`Location`) — Spawn position.
  - `entity_cls` (`type | EntityType | str`) — Entity type to spawn.
  - `**kwargs` — Additional spawn options.
- **Returns:** `Awaitable[Entity]`

```python
zombie = await world.spawn(Location(0, 64, 0), EntityType.ZOMBIE)
```

### spawn_entity

```python
entity = await world.spawn_entity(location, entity_type, **kwargs)
```

Spawn an entity by type name.

- **Parameters:**
  - `location` (`Location`) — Spawn position.
  - `entity_type` (`EntityType` `| str`) — Entity type.
  - `**kwargs` — Additional options.
- **Returns:** `Awaitable[Entity]`

### spawn_particle

```python
await world.spawn_particle(particle, location, count=1, offset_x=0, offset_y=0, offset_z=0, extra=0, data=None, force=False)
```

Spawn particles visible to all players in the world.

- **Parameters:**
  - `particle` (`Particle`) — Particle type.
  - `location` (`Location`) — Center position.
  - `count` (`int`) — Number of particles.
  - `offset_x/y/z` (`float`) — Random offset range on each axis.
  - `extra` (`float`) — Extra data (usually speed).
  - `data` (`Any`) — Particle-specific data (e.g. DustOptions for DUST). Most particles don't accept data.
  - `force` (`bool`) — If `True`, send the particle to all players within 512 blocks, ignoring client particle settings. Default `False` (normal 32-block range).
- **Returns:** `Awaitable[None]`

```python
await world.spawn_particle(Particle.FLAME, player.location, count=50, offset_x=0.5, offset_y=1, offset_z=0.5)
# Force particles visible at long range
await world.spawn_particle(Particle.END_ROD, loc, count=10, force=True)
```

### play_sound

```python
world.play_sound(location, sound, volume=1.0, pitch=1.0)
```

Play a sound at a location, audible to nearby players.

- **Parameters:**
  - `location` (`Location`) — Sound source position.
  - `sound` (`Sound`) — Sound to play.
  - `volume` (`float`) — Volume. Default 1.0.
  - `pitch` (`float`) — Pitch. Default 1.0.
- **Returns:** `Awaitable[None]`

### strike_lightning

```python
entity = await world.strike_lightning(location)
```

Strike lightning at a location. This deals damage and starts fires.

- **Parameters:**
  - `location` (`Location`) — Strike position.
- **Returns:** `Awaitable[Entity]` — The lightning entity.

### strike_lightning_effect

```python
await world.strike_lightning_effect(location)
```

Strike visual-only lightning (no damage, no fire).

- **Parameters:**
  - `location` (`Location`) — Strike position.
- **Returns:** `Awaitable[None]`

---

## Time & Weather

All time and weather values are settable via property syntax (see Attributes above). For example:

```python
world.time = 6000               # Set to noon
world.difficulty = Difficulty.HARD
world.has_storm = False          # Clear weather
```

### at_time

```python
@world.at_time(time)
async def handler(world):
    ...
```

Register a handler that runs every time this world crosses the specified time of day. Useful for day/night cycle events.

- **Parameters:**
  - `time` (`WorldTime | int`) — Target time (0–24000 ticks, or a `WorldTime` constant).

```python
world = World(name="world")

@world.at_time(WorldTime.NOON)
async def high_noon(w):
    server.broadcast("It's high noon!")

@world.at_time(WorldTime.DUSK)
async def sunset(w):
    server.broadcast("Night is falling...")

@world.at_time(0)
async def dawn(w):
    server.broadcast("A new day begins!")
```

### set_full_time

> **Deprecated setter method.** Use property syntax instead: `world.full_time = 100000`

### set_difficulty

> **Deprecated setter method.** Use property syntax instead: `world.difficulty = Difficulty.HARD`

### set_spawn_location

> **Deprecated setter method.** Use property syntax instead: `world.spawn_location = location`

### set_storm

> **Deprecated setter method.** Use property syntax instead: `world.has_storm = True`

### set_thundering

> **Deprecated setter method.** Use property syntax instead: `world.is_thundering = True`

### set_weather_duration

> **Deprecated setter method.** Use property syntax instead: `world.weather_duration = 6000`

### set_thunder_duration

> **Deprecated setter method.** Use property syntax instead: `world.thunder_duration = 6000`

---

## Game Rules

### get_game_rule

```python
value = world.get_game_rule(rule)
```

Get a game rule value.

- **Parameters:**
  - `rule` (`str`) — Game rule name (e.g. `"doDaylightCycle"`).
- **Returns:** `bool | int | None`

### set_game_rule

```python
await world.set_game_rule(rule, value)
```

Set a game rule value.

- **Parameters:**
  - `rule` (`str`) — Game rule name.
  - `value` — The value to set.
- **Returns:** `Awaitable[None]`

```python
await world.set_game_rule("doDaylightCycle", False)
await world.set_game_rule("randomTickSpeed", 10)
```

---

## Terrain & Block Queries

### get_highest_block_at

```python
block = world.get_highest_block_at(x, z)
```

Get the highest non-air block at the given X/Z coordinates.

- **Parameters:**
  - `x` (`int`) — X coordinate.
  - `z` (`int`) — Z coordinate.
- **Returns:** `Block`

### generate_tree

```python
result = world.generate_tree(location, tree_type)
```

Generate a tree at the given location.

- **Parameters:**
  - `location` (`Location`) — Base location.
  - `tree_type` (`str`) — Tree type (e.g. `"OAK"`, `"BIRCH"`, `"JUNGLE"`).
- **Returns:** `bool`

### get_chunk_at_async

```python
chunk = await world.chunk_at(x, z)
```

Asynchronously load a chunk at chunk coordinates.

- **Parameters:**
  - `x` (`int`) — Chunk X.
  - `z` (`int`) — Chunk Z.
- **Returns:** `Awaitable[Chunk]`

---

## Advanced Entity Queries

### entities_in_box

```python
entities = world.entities_in_box(location, dx, dy, dz)
```

Get entities within a bounding box centered on a location.

- **Parameters:**
  - `location` (`Location`) — Center.
  - `dx` (`float`) — Half-width on X axis.
  - `dy` (`float`) — Half-height on Y axis.
  - `dz` (`float`) — Half-width on Z axis.
- **Returns:** `list[Entity]`

### find_entities

```python
entities = world.find_entities(location, radius, predicate=None, entity_type=None)
```

Find entities within a radius, optionally filtered by type.

- **Parameters:**
  - `location` (`Location`) — Center.
  - `radius` (`float`) — Search radius.
  - `predicate` (`callable | None`) — Optional filter function.
  - `entity_type` (`str | None`) — Optional entity type name filter.
- **Returns:** `list[Entity]`

### batch_spawn

```python
entities = world.batch_spawn(specs)
```

Spawn multiple entities in a single call.

- **Parameters:**
  - `specs` (`list[BatchSpawnSpec]`) — Each entry contains an `EntityType | str` `type` and a `Location` or three-dimensional coordinate `location`.
- **Returns:** `list[Entity]`

### ray_trace

```python
result = world.ray_trace(start, direction, max_distance)
```

Perform a ray trace from a start location in a direction.

- **Parameters:**
  - `start` (`Location`) — Start position.
  - `direction` (`Vector`) — Direction vector.
  - `max_distance` (`float`) — Maximum trace distance.
- **Returns:** `BlockRayTraceResult | None` — A mapping with the hit `block` and `position`, or `None`.

---

## Async Bulk Operations

### fill_over_ticks

```python
await world.fill_over_ticks(x1, y1, z1, x2, y2, z2, material, blocks_per_tick=256)
```

Fill a region asynchronously over multiple ticks to avoid lag spikes.

- **Parameters:**
  - `x1, y1, z1` (`int`) — First corner.
  - `x2, y2, z2` (`int`) — Opposite corner.
  - `material` (`str`) — Block material.
  - `blocks_per_tick` (`int`) — Blocks to process per tick. Default `256`.
- **Returns:** `Awaitable[None]`

### replace_over_ticks

```python
await world.replace_over_ticks(x1, y1, z1, x2, y2, z2, from_material, to_material, blocks_per_tick=256)
```

Replace blocks asynchronously over multiple ticks.

- **Parameters:**
  - `x1, y1, z1` (`int`) — First corner.
  - `x2, y2, z2` (`int`) — Opposite corner.
  - `from_material` (`str`) — Material to replace.
  - `to_material` (`str`) — Replacement material.
  - `blocks_per_tick` (`int`) — Default `256`.
- **Returns:** `Awaitable[None]`

---

## Region Utilities

These methods operate on regions of blocks in the world. Position arguments accept `Location`, `tuple[int,int,int]`, or `Vector`.

### set_block

```python
count = await world.set_block(x, y, z, material, apply_physics=False)
```

Set a single block.

- **Parameters:**
  - `x, y, z` (`int`) — Block coordinates.
  - `material` (`Material` `| str`) — Block material.
  - `apply_physics` (`bool`) — Whether to trigger physics updates. Default `False`.
- **Returns:** `Awaitable[int]` — Number of blocks changed (0 or 1).

### fill

```python
count = await world.fill(pos1, pos2, material, apply_physics=False)
```

Fill a cuboid region with a material.

- **Parameters:**
  - `pos1` — First corner.
  - `pos2` — Opposite corner.
  - `material` (`Material` `| str`) — Block material.
  - `apply_physics` (`bool`) — Default `False`.
- **Returns:** `Awaitable[int]` — Number of blocks changed.

```python
await world.fill((0, 60, 0), (10, 70, 10), Material.STONE)
```

### replace

```python
count = await world.replace(pos1, pos2, from_material, to_material)
```

Replace all blocks of one material with another in a region.

- **Parameters:**
  - `pos1` — First corner.
  - `pos2` — Opposite corner.
  - `from_material` (`Material` `| str`) — Material to replace.
  - `to_material` (`Material` `| str`) — Replacement material.
- **Returns:** `Awaitable[int]` — Number of blocks replaced.

```python
await world.replace((0, 60, 0), (10, 70, 10), "DIRT", "GRASS_BLOCK")
```

### fill_sphere

```python
count = await world.fill_sphere(center, radius, material, hollow=False)
```

Fill a sphere with a material.

- **Parameters:**
  - `center` — Center position.
  - `radius` (`float`) — Sphere radius in blocks.
  - `material` (`Material` `| str`) — Block material.
  - `hollow` (`bool`) — If `True`, only the shell is filled.
- **Returns:** `Awaitable[int]` — Number of blocks changed.

```python
await world.fill_sphere(player.location, 5, Material.GLASS, hollow=True)
```

### fill_cylinder

```python
count = await world.fill_cylinder(center, radius, height, material, hollow=False)
```

Fill a vertical cylinder.

- **Parameters:**
  - `center` — Center of the base.
  - `radius` (`float`) — Cylinder radius.
  - `height` (`int`) — Height in blocks.
  - `material` (`Material` `| str`) — Block material.
  - `hollow` (`bool`) — If `True`, only the walls are filled.
- **Returns:** `Awaitable[int]`

### fill_line

```python
count = await world.fill_line(start, end, material)
```

Place blocks along a line between two points.

- **Parameters:**
  - `start` — Start position.
  - `end` — End position.
  - `material` (`Material` `| str`) — Block material.
- **Returns:** `Awaitable[int]`

---

## Particle Shape Utilities

All particle shape methods accept optional `offset_x`, `offset_y`, `offset_z`, `extra` parameters for per-particle randomization.

### particle_line

```python
count = await world.particle_line(start, end, particle, density=4.0)
```

Draw a line of particles between two points.

- **Parameters:**
  - `start` — Start position.
  - `end` — End position.
  - `particle` (`Particle` `| str`) — Particle type.
  - `density` (`float`) — Particles per block. Default 4.0.
- **Returns:** `Awaitable[int]` — Number of particles spawned.

### particle_sphere

```python
count = await world.particle_sphere(center, radius, particle, density=4.0, hollow=True)
```

Draw a sphere of particles.

- **Parameters:**
  - `center` — Center position.
  - `radius` (`float`) — Sphere radius.
  - `particle` (`Particle` `| str`) — Particle type.
  - `density` (`float`) — Particles per block. Default 4.0.
  - `hollow` (`bool`) — If `True`, only surface particles. Default `True`.
- **Returns:** `Awaitable[int]`

### particle_cube

```python
count = await world.particle_cube(pos1, pos2, particle, density=4.0, hollow=True)
```

Draw a cuboid of particles.

- **Parameters:**
  - `pos1` — First corner.
  - `pos2` — Opposite corner.
  - `particle` (`Particle` `| str`) — Particle type.
  - `density` (`float`) — Default 4.0.
  - `hollow` (`bool`) — Default `True`.
- **Returns:** `Awaitable[int]`

### particle_ring

```python
count = await world.particle_ring(center, radius, particle, density=4.0)
```

Draw a horizontal ring of particles.

- **Parameters:**
  - `center` — Center position.
  - `radius` (`float`) — Ring radius.
  - `particle` (`Particle` `| str`) — Particle type.
  - `density` (`float`) — Default 4.0.
- **Returns:** `Awaitable[int]`

---

## Entity Spawn Helpers

### spawn_at_player

```python
entity = await world.spawn_at_player(player, entity_type, offset=None, **kwargs)
```

Spawn an entity at a player's current position with an optional offset.

- **Parameters:**
  - `player` (`Player`) — The player.
  - `entity_type` (`EntityType` `| str`) — Entity type to spawn.
  - `offset` (`Vector` `| tuple | None`) — Offset from player position.
  - `**kwargs` — Additional spawn options.
- **Returns:** `Awaitable[Entity]`

```python
zombie = await world.spawn_at_player(player, "ZOMBIE", offset=(2, 0, 0))
```

### spawn_projectile

```python
entity = await world.spawn_projectile(shooter, entity_type, velocity=None, **kwargs)
```

Spawn a projectile from an entity with an optional initial velocity.

- **Parameters:**
  - `shooter` (`Entity`) — The entity shooting the projectile.
  - `entity_type` (`EntityType` `| str`) — Projectile type (e.g. `"ARROW"`, `"FIREBALL"`).
  - `velocity` (`Vector` `| tuple | None`) — Initial velocity.
  - `**kwargs` — Additional options.
- **Returns:** `Awaitable[Entity]`

### spawn_with_nbt

```python
entity = await world.spawn_with_nbt(location, entity_type, nbt, **kwargs)
```

Spawn an entity with custom SNBT (Stringified NBT) data.

- **Parameters:**
  - `location` (`Location`) — Spawn position.
  - `entity_type` (`EntityType` `| str`) — Entity type.
  - `nbt` (`str`) — SNBT string.
  - `**kwargs` — Additional options.
- **Returns:** `Awaitable[Entity]`

```python
await world.spawn_with_nbt(loc, "ZOMBIE", '{IsBaby:1b,CustomName:\'{"text":"Baby Zombie"}\'}')
```

---

## World Utilities

### create_explosion

```python
await world.create_explosion(location, power=4.0, fire=False)
```

Create an explosion at the given location.

- **Parameters:**
  - `location` (`Location`) — Center of the explosion.
  - `power` (`float`) — Explosion power. Default 4.0 (TNT-strength).
  - `fire` (`bool`) — Whether the explosion sets fire. Default `False`.
- **Returns:** `Awaitable[None]`

```python
await world.create_explosion(player.location, power=2.0, fire=True)
```

### entities_near

```python
entities = await world.entities_near(location, radius)
```

Get all entities within a radius of the location.

- **Parameters:**
  - `location` (`Location`) — Center position.
  - `radius` (`float`) — Search radius in blocks.
- **Returns:** `list[Entity]`

```python
nearby = await world.entities_near(player.location, 10)
for e in nearby:
    e.fire_ticks = 100
```

### blocks_near

```python
blocks = world.blocks_near(location, radius)
```

Get all blocks within a cubic radius of the location. **Synchronous** — returns a pre-built list of `Block` proxies.

- **Parameters:**
  - `location` (`Location`) — Center position.
  - `radius` (`int`) — Cubic radius in blocks.
- **Returns:** `list[Block]`

```python
for block in world.blocks_near(player.location, 3):
    if block.type.name == "DIAMOND_ORE":
        player.send_message("Diamond nearby!")
```

---

## Dimension

The `Dimension` type represents a world's dimension. It's available as a property on `World` objects.

### Properties

#### name

- **Type:** `str`

The dimension name (e.g. `"OVERWORLD"`, `"THE_NETHER"`, `"THE_END"`).

```python
world = player.world
dim = world.dimension
print(dim.name)  # "OVERWORLD"
```

---

## WorldTime Class

The `WorldTime` class represents a Minecraft time of day (0–24000 ticks) with utilities for conversion and comparison.

### Constructor

```python
WorldTime(ticks: int)
```

Create a `WorldTime` from a tick value. Automatically wraps to 0–24000.

### Class Methods

#### from_hours

```python
WorldTime.from_hours(hours: float) -> WorldTime
```

Create from a 24-hour clock value. `6.0` = dawn (tick 0), `12.0` = noon (tick 6000).

```python
noon = WorldTime.from_hours(12.0)   # WorldTime(ticks=6000)
midnight = WorldTime.from_hours(0)  # WorldTime(ticks=18000)
```

### Constants

| Constant | Ticks | Real-world equivalent |
| -------- | ----- | -------------------- |
| `WorldTime.DAWN` | 0 | 6:00 AM |
| `WorldTime.NOON` | 6000 | 12:00 PM |
| `WorldTime.DUSK` | 12000 | 6:00 PM |
| `WorldTime.MIDNIGHT` | 18000 | 12:00 AM |

### Properties

#### ticks

- **Type:** `int`

The raw tick value (0–24000).

#### hours

- **Type:** `float`

The time as a 24-hour clock value (0.0–24.0).

#### is_day

- **Type:** `bool`

`True` when ticks are in the 0–12000 range (daytime).

#### is_night

- **Type:** `bool`

`True` when ticks are 12000+ (nighttime).

### Example

```python
from bridge import WorldTime, World, server

world = World(name="world")

# Check time of day
t = world.time
if t.is_night:
    server.broadcast("It's dark outside!")

# Schedule events at specific times
@world.at_time(WorldTime.NOON)
async def noon_event(w):
    server.broadcast("The sun is at its peak!")

@world.at_time(WorldTime.MIDNIGHT)
async def midnight_event(w):
    server.broadcast("Beware the creatures of the night!")
```
