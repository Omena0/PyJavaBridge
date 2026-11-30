"""Functional cases for world/item/quest extensions."""

from __future__ import annotations

from typing import Any, Dict

from .registry import case

_REGIONS: Dict[str, Any] = {}


@case("ext_custom_item")
async def ext_custom_item(event: Any, data: Dict[str, Any]) -> Any:
    """Register a custom item, give it, and look it up in the global registry."""
    from bridge.extensions.custom_item import CustomItem

    item_id = str(data["id"])
    item = CustomItem(item_id, "DIAMOND")
    item.name(str(data.get("name", "Probe Item"))).amount(2)
    await item.give(event.player, 2)
    snapshot = []
    for slot in range(int(event.player.inventory.size)):
        held = await event.player.inventory.get_item(slot)
        if held is not None:
            snapshot.append({
                "material": str(getattr(held, "type", "")),
                "amount": int(getattr(held, "amount", 0)),
            })
    found = CustomItem.get(item_id)
    return {
        "found": found is not None,
        "all_has": item_id in CustomItem.all(),
        "material": str(getattr(found, "material", "")),
        "snapshot": snapshot,
    }


@case("ext_npc")
async def ext_npc(event: Any, data: Dict[str, Any]) -> Any:
    """Spawn a named NPC, verify its handle, then remove it."""
    from bridge import Location, server
    from bridge.extensions.npc import NPC

    w = await server.world("world")
    loc = Location(float(data["x"]), float(data["y"]), float(data["z"]), world=w)
    npc = await NPC.spawn(loc, "ZOMBIE", name=str(data["name"]))
    await server.after(2)
    info = {
        "uuid": str(npc.uuid) if npc.uuid else None,
        "x": npc.location.x,
        "y": npc.location.y,
        "z": npc.location.z,
    }
    if data.get("keep"):
        _REGIONS["npc"] = npc
    else:
        await npc.remove()
        await server.after(2)
    return info


@case("ext_npc_remove")
async def ext_npc_remove(event: Any, data: Dict[str, Any]) -> Any:
    """Remove a kept NPC."""
    from bridge import server

    npc = _REGIONS.pop("npc")
    await npc.remove()
    await server.after(2)
    return {"removed": True}


@case("ext_region")
async def ext_region(event: Any, data: Dict[str, Any]) -> Any:
    """Create a region, enter and exit it with a real player, and report callbacks."""
    from bridge import Location, server
    from bridge.extensions.region import Region

    name = str(data["name"])
    x1, y1, z1 = float(data["x1"]), float(data["y1"]), float(data["z1"])
    x2, y2, z2 = float(data["x2"]), float(data["y2"]), float(data["z2"])
    region = Region(name, "world", x1, y1, z1, x2, y2, z2)
    events = []

    @region.on_enter
    def on_enter(player, reg):
        events.append("enter")
        player.send_message(f"REGION-ENTER:{reg.name}")

    @region.on_exit
    def on_exit(player, reg):
        events.append("exit")
        player.send_message(f"REGION-EXIT:{reg.name}")

    p = event.player
    inside_initial = region.is_inside(p)
    w = await server.world("world")
    await p.teleport(Location(float(data["in_x"]), float(data["in_y"]), float(data["in_z"]), world=w))
    await server.after(30)
    inside_after = region.is_inside(p)
    await p.teleport(Location(float(data["out_x"]), float(data["out_y"]), float(data["out_z"]), world=w))
    await server.after(30)
    inside_final = region.is_inside(p)
    region.remove()
    return {
        "initial": inside_initial,
        "after_enter": inside_after,
        "after_exit": inside_final,
        "events": events,
    }


@case("ext_quest")
async def ext_quest(event: Any, data: Dict[str, Any]) -> Any:
    """Accept, start, progress, complete, and fail a quest with callbacks."""
    from bridge.extensions.quest import Quest

    quest = Quest(str(data["name"]), description="probe quest")
    completed = []

    @quest.on_complete
    def on_complete(q, player):
        completed.append(str(player.name))
        player.send_message(f"QUEST-COMPLETE:{q.name}")

    @quest.progress_getter
    def progress(q, player):
        return 0.75

    p = event.player
    before = quest.status(p)
    quest.accept(p)
    accepted = quest.status(p)
    quest.start(p)
    started = quest.status(p)
    progress = quest.progress(p)
    start_time = quest.start_time(p)
    quest.complete(p)
    completed_status = quest.status(p)
    end_time = quest.end_time(p)

    second = Quest(str(data["name"]) + "-fail")
    second.accept(p)
    second.start(p)
    second.fail(p)
    failed = second.status(p)
    return {
        "before": before,
        "accepted": accepted,
        "started": started,
        "progress": progress,
        "start_time_positive": bool(start_time and start_time > 0),
        "completed": completed_status,
        "end_after_start": bool(end_time and start_time and end_time >= start_time),
        "failed": failed,
        "callback_players": completed,
    }


@case("ext_loot")
async def ext_loot(event: Any, data: Dict[str, Any]) -> Any:
    """Generate deterministic loot and insert it into the real player inventory."""
    from bridge import ItemBuilder
    from bridge.extensions.loot_table import LootPool

    pool = LootPool("probe", rolls=3)
    pool.add(ItemBuilder("NETHERITE_INGOT").build(), weight=1, min_amount=2, max_amount=4)
    generated = pool.generate()
    amounts = [int(item.fields.get("amount", 1)) for item in generated]
    inserted = pool.generate_into(event.player.inventory)
    snapshot = []
    for slot in range(int(event.player.inventory.size)):
        held = await event.player.inventory.get_item(slot)
        if held is not None:
            snapshot.append({
                "slot": slot,
                "type": str(getattr(held, "type", "")),
                "amount": int(getattr(held, "amount", 0)),
            })
    return {
        "generated": len(generated),
        "amounts": amounts,
        "inserted": len(inserted),
        "inserted_amounts": [int(item.fields.get("amount", 1)) for item in inserted],
        "materials": [str(getattr(item.fields.get("type", ""), "name", item.fields.get("type", ""))) for item in generated],
        "snapshot": snapshot,
    }
