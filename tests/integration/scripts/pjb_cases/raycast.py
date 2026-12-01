from __future__ import annotations

from typing import Any, Dict

from .registry import case


@case("world_raycast")
async def world_raycast(event: Any, data: Dict[str, Any]) -> Any:
    from bridge import raycast, server

    world = await server.world(str(data.get("world", "world")))
    start = tuple(float(value) for value in data["start"])
    max_distance = float(data.get("max_distance", 8.0))
    hit = await raycast(
        world,
        start,
        (float(data["hit_yaw"]), float(data.get("pitch", 0.0))),
        max_distance=max_distance,
        ray_size=0.0,
        include_entities=False,
        include_blocks=True,
        ignore_passable=True,
    )
    miss = await raycast(
        world,
        start,
        (float(data["miss_yaw"]), float(data.get("pitch", 0.0))),
        max_distance=max_distance,
        ray_size=0.0,
        include_entities=False,
        include_blocks=True,
        ignore_passable=True,
    )
    return {
        "hit": None if hit is None else {
            "block": str(hit.block.type) if hit.block is not None else None,
            "x": hit.x,
            "y": hit.y,
            "z": hit.z,
            "distance": hit.distance,
            "face": hit.hit_face,
        },
        "miss": None if miss is None else {
            "block": str(miss.block.type) if miss.block is not None else None,
            "x": miss.x,
            "y": miss.y,
            "z": miss.z,
            "distance": miss.distance,
            "face": miss.hit_face,
        },
    }
