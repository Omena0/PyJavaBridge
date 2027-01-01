"""World/block functional cases.

Each case mutates or reads real world state through the public Python API and
returns the raw observation. The Node test verifies the same coordinates with
Mineflayer's independent block view (bot.blockAt).
"""

from __future__ import annotations

from typing import Any, Dict

from .registry import case, material, world


@case("world_build_height")
async def world_build_height(event: Any, data: Dict[str, Any]) -> Any:
    w = await world(data)
    return {
        "min_height": w.min_height,
        "max_height": w.max_height,
        "sea_level": w.sea_level,
    }


@case("world_chunk_generated")
async def world_chunk_generated(event: Any, data: Dict[str, Any]) -> Any:
    w = await world(data)
    return {"generated": w.is_chunk_generated(0, 0)}


@case("world_border_contains")
async def world_border_contains(event: Any, data: Dict[str, Any]) -> Any:
    from bridge import Location

    w = await world(data)
    original = w.world_border
    try:
        w.world_border = {"center_x": 0.0, "center_z": 0.0, "size": 20.0}
        inside = w.is_inside_border(Location(0.0, 64.0, 0.0, world=w))
        outside = w.is_inside_border(Location(11.0, 64.0, 0.0, world=w))
        return {"inside": inside, "outside": outside, "size": w.world_border["size"]}
    finally:
        w.world_border = original


async def _block_type(w: Any, x: int, y: int, z: int) -> str:
    block = await w.block_at(x, y, z)
    return str(block.type)


@case("world_get_block")
async def world_get_block(event: Any, data: Dict[str, Any]) -> Any:
    """Read one block via world.block_at and report its type."""
    x, y, z = int(data["x"]), int(data["y"]), int(data["z"])
    w = await world(data)
    return {"x": x, "y": y, "z": z, "type": await _block_type(w, x, y, z)}


@case("world_set_block")
async def world_set_block(event: Any, data: Dict[str, Any]) -> Any:
    """Set one block via world.set_block, then read it back through block_at."""
    x, y, z = int(data["x"]), int(data["y"]), int(data["z"])
    mat = str(data["material"])
    w = await world(data)
    before = await _block_type(w, x, y, z)
    await w.set_block(x, y, z, material(mat))
    after = await _block_type(w, x, y, z)
    return {"x": x, "y": y, "z": z, "material": mat, "before": before, "after": after}


@case("world_block_set_type")
async def world_block_set_type(event: Any, data: Dict[str, Any]) -> Any:
    """Resolve a Block, set Block.type, and read the resulting type."""
    x, y, z = int(data["x"]), int(data["y"]), int(data["z"])
    mat = str(data["material"])
    w = await world(data)
    block = await w.block_at(x, y, z)
    before = str(block.type)
    block.type = material(mat)
    after = await _block_type(w, x, y, z)
    return {"x": x, "y": y, "z": z, "material": mat, "before": before, "after": after}


@case("world_fill")
async def world_fill(event: Any, data: Dict[str, Any]) -> Any:
    """Fill a box via world.fill and report all eight corners read back."""
    x1, y1, z1 = int(data["x1"]), int(data["y1"]), int(data["z1"])
    x2, y2, z2 = int(data["x2"]), int(data["y2"]), int(data["z2"])
    mat = str(data["material"])
    from bridge import Location

    w = await world(data)
    await w.fill(Location(x1, y1, z1, world=w), Location(x2, y2, z2, world=w), material(mat))
    corners = []
    for x in (x1, x2):
        for y in (y1, y2):
            for z in (z1, z2):
                corners.append({"x": x, "y": y, "z": z, "type": await _block_type(w, x, y, z)})
    return {"material": mat, "corners": corners}


@case("world_replace")
async def world_replace(event: Any, data: Dict[str, Any]) -> Any:
    """Replace one material with another inside a box via world.replace."""
    x1, y1, z1 = int(data["x1"]), int(data["y1"]), int(data["z1"])
    x2, y2, z2 = int(data["x2"]), int(data["y2"]), int(data["z2"])
    from bridge import Location

    w = await world(data)
    await w.replace(
        Location(x1, y1, z1, world=w),
        Location(x2, y2, z2, world=w),
        material(data["from"]),
        material(data["to"]),
    )
    types = []
    for x in range(x1, x2 + 1):
        for y in range(y1, y2 + 1):
            for z in range(z1, z2 + 1):
                types.append(await _block_type(w, x, y, z))
    return {"types": types}


@case("world_chunk_force_loaded")
async def world_chunk_force_loaded(event: Any, data: Dict[str, Any]) -> Any:
    """Toggle a real chunk's force-loaded state and release it afterward."""
    w = await world(data)
    chunk = await w.chunk_at(int(data["x"]) // 16, int(data["z"]) // 16)
    await chunk.set_force_loaded(False)
    try:
        await chunk.set_force_loaded(True)
        during = chunk.is_force_loaded
    finally:
        await chunk.set_force_loaded(False)
    return {"during": during, "after": chunk.is_force_loaded}


@case("world_chunk_inhabited_time")
async def world_chunk_inhabited_time(event: Any, data: Dict[str, Any]) -> Any:
    """Set and read a chunk's inhabited time, restoring the original value."""
    w = await world(data)
    chunk = await w.chunk_at(int(data["x"]) // 16, int(data["z"]) // 16)
    original = chunk.inhabited_time
    requested = max(original + 10_000, 10_000_000)
    try:
        await chunk.set_inhabited_time(requested)
        observed = chunk.inhabited_time
    finally:
        await chunk.set_inhabited_time(original)
    return {"requested": requested, "observed": observed}


@case("world_chunk_entities")
async def world_chunk_entities(event: Any, data: Dict[str, Any]) -> Any:
    """Verify a spawned entity is present in its chunk's live entity list."""
    from bridge import EntityType, Location

    w = await world(data)
    x, z = int(data["x"]), int(data["z"])
    chunk = await w.chunk_at(x // 16, z // 16)
    entity = await w.spawn_entity(Location(x + 0.5, -59, z + 0.5, world=w), EntityType.ARMOR_STAND)
    try:
        entity_uuid = str(entity.uuid)
        found = any(str(chunk_entity.uuid) == entity_uuid for chunk_entity in chunk.entities)
        return {"entity_uuid": entity_uuid, "found": found}
    finally:
        await entity.remove()


@case("world_batch_spawn")
async def world_batch_spawn(event: Any, data: Dict[str, Any]) -> Any:
    from bridge import EntityType, Location

    w = await world(data)
    x, z = int(data["x"]), int(data["z"])
    entities = w.batch_spawn([
        {"location": Location(x + 0.5, -59, z + 0.5, world=w), "type": EntityType.ARMOR_STAND},
        {"location": Location(x + 1.5, -59, z + 0.5, world=w), "type": EntityType.ARMOR_STAND},
    ])
    try:
        chunk = await w.chunk_at(x // 16, z // 16)
        spawned_ids = [str(entity.uuid) for entity in entities]
        chunk_ids = {str(entity.uuid) for entity in chunk.entities}
        return {
            "count": len(entities),
            "all_present": all(entity_id in chunk_ids for entity_id in spawned_ids),
        }
    finally:
        for entity in entities:
            await entity.remove()


@case("world_biome")
async def world_biome(event: Any, data: Dict[str, Any]) -> Any:
    """Set and read a biome at a block coordinate, restoring the original."""
    w = await world(data)
    x, y, z = int(data["x"]), int(data["y"]), int(data["z"])
    original = w.biome_at(x, y, z)
    try:
        await w.set_biome(x, y, z, "DESERT")
        observed = w.biome_at(x, y, z)
    finally:
        await w.set_biome(x, y, z, original)
    return {"observed": str(observed)}
