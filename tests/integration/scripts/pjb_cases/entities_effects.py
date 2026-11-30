"""World entity and potion-effect functional cases."""

from __future__ import annotations

from typing import Any, Dict

from .registry import case

_ENTITIES: Dict[str, Any] = {}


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


@case("entity_teleport")
async def entity_teleport(event: Any, data: Dict[str, Any]) -> Any:
    """Teleport a previously spawned entity and report its new location."""
    from bridge import Location

    token = str(data["token"])
    from bridge import server

    entity = _ENTITIES[token]
    w = await _world(str(data.get("world", "world")))
    entity.teleport(Location(float(data["x"]), float(data["y"]), float(data["z"]), world=w))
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
    return {"removed": descriptor}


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
