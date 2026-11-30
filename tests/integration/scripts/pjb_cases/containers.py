"""Container (chest) functional cases using the public block inventory API."""

from __future__ import annotations

from typing import Any, Dict

from .registry import case, material


async def _chest_inventory(data: Dict[str, Any]) -> Any:
    from bridge import server

    w = await server.world(str(data.get("world", "world")))
    x, y, z = int(data["x"]), int(data["y"]), int(data["z"])
    block = await w.block_at(x, y, z)
    if not bool(block.is_container):
        raise RuntimeError(f"not a container at {x},{y},{z}")
    if str(block.type) != "CHEST":
        raise RuntimeError(f"expected CHEST at {x},{y},{z}, got {block.type}")
    return block.inventory


async def _snapshot(inv: Any) -> Dict[str, Any]:
    items = []
    for slot in range(int(inv.size)):
        item = await inv.get_item(slot)
        if item is None:
            continue
        items.append({
            "slot": slot,
            "material": str(getattr(item, "type", "")),
            "amount": int(getattr(item, "amount", 0)),
        })
    return {"size": int(inv.size), "items": items}


@case("container_add")
async def container_add(event: Any, data: Dict[str, Any]) -> Any:
    """Insert an item built by the public API into a real chest inventory."""
    from bridge import ItemBuilder

    inv = await _chest_inventory(data)
    item = ItemBuilder(material(str(data["material"]))).amount(int(data.get("amount", 1))).build()
    await inv.add_item(item)
    return await _snapshot(inv)


@case("container_snapshot")
async def container_snapshot(event: Any, data: Dict[str, Any]) -> Any:
    """Read the real chest inventory through the public API."""
    inv = await _chest_inventory(data)
    return await _snapshot(inv)


@case("container_clear")
async def container_clear(event: Any, data: Dict[str, Any]) -> Any:
    """Clear the real chest inventory through the public API."""
    inv = await _chest_inventory(data)
    await inv.clear()
    return await _snapshot(inv)
