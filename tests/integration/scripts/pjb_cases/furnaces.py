from __future__ import annotations

from typing import Any, Dict

from .registry import case, world


@case("world_furnace_smelt")
async def world_furnace_smelt(event: Any, data: Dict[str, Any]) -> Any:
    """Feed a furnace through its public inventory and start a real smelt."""
    from bridge import ItemBuilder, server

    x, y, z = int(data["x"]), int(data["y"]), int(data["z"])
    w = await world(data)
    block = await w.block_at(x, y, z)
    if str(block.type) != "FURNACE":
        raise RuntimeError(f"expected FURNACE at {x},{y},{z}, got {block.type}")
    inventory = block.inventory
    await inventory.set_item(0, ItemBuilder("IRON_ORE").build())
    await inventory.set_item(1, ItemBuilder("COAL").build())
    block.furnace_burn_time = 1200
    await server.after(2)
    return {
        "input": str((await inventory.get_item(0)).type),
        "fuel": str((await inventory.get_item(1)).type),
        "burn_time": int(block.furnace_burn_time),
    }
