from __future__ import annotations

from typing import Any, Dict

from .registry import case, material


async def _snapshot(player: Any) -> list:
    inventory = player.inventory
    items = []
    for slot in range(int(inventory.size)):
        item = await inventory.get_item(slot)
        if item is not None:
            items.append({
                "slot": slot,
                "material": str(getattr(item, "type", None)),
                "amount": int(getattr(item, "amount", 0)),
                "name": getattr(item, "name", None),
            })
    return items


@case("player_give_item")
async def player_give_item(event: Any, data: Dict[str, Any]) -> Any:
    from bridge import ItemBuilder

    item = ItemBuilder(material(str(data["material"]))).amount(int(data.get("amount", 1)))
    if data.get("name"):
        item = item.name(str(data["name"]))
    await event.player.inventory.add_item(item.build())
    return {"snapshot": await _snapshot(event.player)}


@case("player_inventory")
async def player_inventory(event: Any, data: Dict[str, Any]) -> Any:
    return {"snapshot": await _snapshot(event.player)}


@case("player_send_message")
async def player_send_message(event: Any, data: Dict[str, Any]) -> Any:
    token = str(data["token"])
    event.player.send_message(token)
    return {"token": token}


@case("player_send_action_bar")
async def player_send_action_bar(event: Any, data: Dict[str, Any]) -> Any:
    token = str(data["token"])
    event.player.send_action_bar(token)
    return {"token": token}


@case("player_teleport")
async def player_teleport(event: Any, data: Dict[str, Any]) -> Any:
    from bridge import Location, server

    world = await server.world(str(data.get("world", "world")))
    event.player.teleport(Location(float(data["x"]), float(data["y"]), float(data["z"]), world=world))
    await server.after(2)
    position = event.player.location
    return {"x": position.x, "y": position.y, "z": position.z}


@case("player_game_mode")
async def player_game_mode(event: Any, data: Dict[str, Any]) -> Any:
    return {"mode": str(event.player.game_mode)}


@case("player_health")
async def player_health(event: Any, data: Dict[str, Any]) -> Any:
    health = float(data["health"])
    food = int(data.get("food", 20))
    event.player.set_health(health)
    event.player.set_food_level(food)
    return {"health": event.player.health, "food": event.player.food_level}


@case("player_reset_inventory")
async def player_reset_inventory(event: Any, data: Dict[str, Any]) -> Any:
    inventory = event.player.inventory
    before = await _snapshot(event.player)
    await inventory.clear()
    after = await _snapshot(event.player)
    return {"before": before, "after": after}
