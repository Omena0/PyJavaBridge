"""World entity and potion-effect functional cases."""

from __future__ import annotations

from typing import Any, Dict

from .registry import case

_ENTITIES: Dict[str, Any] = {}
_REMOVED: Dict[str, Any] = {}


async def _world(name: str = "world") -> Any:
    from bridge import server

    return await server.world(name)


async def _describe(entity: Any) -> Dict[str, Any]:
    loc = entity.location
    return {
        "uuid": str(entity.uuid),
        "type": str(getattr(entity, "type", "")),
        "x": loc.x,
        "y": loc.y,
        "z": loc.z,
    }


@case("entity_spawn")
async def entity_spawn(event: Any, data: Dict[str, Any]) -> Any:
    """Spawn a real entity through the public API and keep its handle."""
    from bridge import Entity, Location

    token = str(data["token"])
    w = await _world(str(data.get("world", "world")))
    loc = Location(float(data["x"]), float(data["y"]), float(data["z"]), world=w)
    entity = await Entity.spawn(str(data["type"]).upper(), loc)
    _ENTITIES[token] = entity
    return await _describe(entity)


@case("entity_on_ground")
async def entity_on_ground(event: Any, data: Dict[str, Any]) -> Any:
    """Read on-ground state from an entity spawned on the world's highest block."""
    from bridge import Entity, Location, server

    w = await _world(str(data.get("world", "world")))
    ground = w.get_highest_block_at(0, 0)
    entity = await Entity.spawn("ARMOR_STAND", Location(0.5, ground.y + 1, 0.5, world=w))
    await server.after(2)
    is_on_ground = entity.is_on_ground
    entity.remove()
    return {"is_on_ground": is_on_ground}


@case("entity_fall_distance")
async def entity_fall_distance(event: Any, data: Dict[str, Any]) -> Any:
    """Set and read fall distance on a real spawned entity."""
    from bridge import Entity, Location, server

    w = await _world(str(data.get("world", "world")))
    ground = w.get_highest_block_at(0, 0)
    entity = await Entity.spawn("ARMOR_STAND", Location(0.5, ground.y + 1, 0.5, world=w))
    expected = float(data.get("distance", 3.25))
    await entity.set_fall_distance(expected)
    distance = entity.fall_distance
    entity.remove()
    await server.after(1)
    return {"fall_distance": distance}


@case("entity_invulnerability")
async def entity_invulnerability(event: Any, data: Dict[str, Any]) -> Any:
    """Read, update, and restore an entity's invulnerability state."""
    from bridge import Entity, Location, server

    w = await _world(str(data.get("world", "world")))
    ground = w.get_highest_block_at(0, 0)
    entity = await Entity.spawn("ARMOR_STAND", Location(0.5, ground.y + 1, 0.5, world=w))
    before = entity.is_invulnerable
    await entity.set_invulnerable(True)
    after = entity.is_invulnerable
    await entity.set_invulnerable(False)
    entity.remove()
    await server.after(1)
    return {"before": before, "after": after}


@case("entity_glowing")
async def entity_glowing(event: Any, data: Dict[str, Any]) -> Any:
    """Read, update, and restore an entity's glowing state."""
    from bridge import Entity, Location, server

    w = await _world(str(data.get("world", "world")))
    ground = w.get_highest_block_at(0, 0)
    entity = await Entity.spawn("ARMOR_STAND", Location(0.5, ground.y + 1, 0.5, world=w))
    before = entity.is_glowing
    await entity.set_glowing(True)
    after = entity.is_glowing
    await entity.set_glowing(False)
    entity.remove()
    await server.after(1)
    return {"before": before, "after": after}


@case("entity_silent")
async def entity_silent(event: Any, data: Dict[str, Any]) -> Any:
    """Read, update, and restore an entity's silent state."""
    from bridge import Entity, Location, server

    w = await _world(str(data.get("world", "world")))
    ground = w.get_highest_block_at(0, 0)
    entity = await Entity.spawn("ARMOR_STAND", Location(0.5, ground.y + 1, 0.5, world=w))
    before = entity.is_silent
    await entity.set_silent(True)
    after = entity.is_silent
    await entity.set_silent(False)
    entity.remove()
    await server.after(1)
    return {"before": before, "after": after}


@case("entity_teleport")
async def entity_teleport(event: Any, data: Dict[str, Any]) -> Any:
    """Teleport a previously spawned entity and report its new location."""
    from bridge import Location

    token = str(data["token"])
    from bridge import server

    entity = _ENTITIES[token]
    w = await _world(str(data.get("world", "world")))
    await entity.teleport(Location(float(data["x"]), float(data["y"]), float(data["z"]), world=w))
    await server.after(2)
    return await _describe(entity)


@case("entity_remove")
async def entity_remove(event: Any, data: Dict[str, Any]) -> Any:
    """Remove a previously spawned entity and report whether it is valid."""
    token = str(data["token"])
    from bridge import server

    entity = _ENTITIES.pop(token)
    descriptor = await _describe(entity)
    entity.remove()
    await server.after(2)
    _REMOVED[token] = entity
    return {"removed": descriptor}


@case("entity_stale_validity")
async def entity_stale_validity(event: Any, data: Dict[str, Any]) -> Any:
    from bridge import EntityGoneException

    entity = _REMOVED[str(data["token"])]
    try:
        return {"valid": entity.is_valid, "error": None}
    except EntityGoneException as exc:
        return {"valid": None, "error": {"type": type(exc).__name__, "message": str(exc)}}


@case("entity_set_properties")
async def entity_set_properties(event: Any, data: Dict[str, Any]) -> Any:
    from bridge import server

    entity = _ENTITIES[str(data["token"])]
    entity.custom_name = str(data["name"])
    entity.custom_name_visible = True
    await server.after(2)
    return {
        "name": entity.custom_name,
        "visible": entity.custom_name_visible,
        "valid": entity.is_valid,
    }


@case("effect_add")
async def effect_add(event: Any, data: Dict[str, Any]) -> Any:
    """Apply a potion effect through the public API."""
    from bridge import Effect

    from bridge import server

    effect = str(data["effect"])
    Effect.apply(
        event.player,
        effect,
        duration=int(data.get("duration", 200)),
        amplifier=int(data.get("amplifier", 1)),
    )
    await server.after(2)
    return {"requested": effect}


@case("effect_remove")
async def effect_remove(event: Any, data: Dict[str, Any]) -> Any:
    """Remove a potion effect through the public API."""
    from bridge import EffectType

    from bridge import server

    effect = str(data["effect"])
    event.player.remove_effect(EffectType.from_name(effect.upper()))
    await server.after(2)
    return {"removed": effect}


@case("effect_list")
async def effect_list(event: Any, data: Dict[str, Any]) -> Any:
    """List active effects through the public API."""
    effects = event.player.effects
    out = []
    for eff in effects or []:
        effect_type = getattr(eff, "type", "")
        type_name = getattr(effect_type, "name", None) or str(effect_type)
        out.append({
            "type": type_name,
            "duration": int(getattr(eff, "duration", 0)),
            "amplifier": int(getattr(eff, "amplifier", 0)),
        })
    return {"effects": out}
