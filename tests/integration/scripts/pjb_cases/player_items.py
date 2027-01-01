from __future__ import annotations

import asyncio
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
    await event.player.teleport(Location(float(data["x"]), float(data["y"]), float(data["z"]), world=world))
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


@case("player_time_weather")
async def player_time_weather(event: Any, data: Dict[str, Any]) -> Any:
    from bridge import WeatherType

    player = event.player
    original_offset = player.player_time_offset
    original_relative = player.is_player_time_relative
    original_weather = player.player_weather
    try:
        await player.set_player_time(6000, relative=False)
        time = player.player_time
        time_offset = player.player_time_offset
        time_relative = player.is_player_time_relative
        await player.set_player_weather(WeatherType.DOWNFALL)
        weather = player.player_weather
    finally:
        if original_relative and original_offset == 0:
            await player.reset_player_time()
        else:
            await player.set_player_time(original_offset, relative=original_relative)
        if original_weather is None:
            await player.reset_player_weather()
        else:
            await player.set_player_weather(original_weather)

    return {
        "time": time,
        "time_offset": time_offset,
        "time_relative": time_relative,
        "weather": weather.name if weather is not None else None,
    }


@case("player_health_scaling")
async def player_health_scaling(event: Any, data: Dict[str, Any]) -> Any:
    player = event.player
    original_scale = player.health_scale
    original_scaled = player.is_health_scaled
    try:
        await player.set_health_scaled(True)
        await player.set_health_scale(40.0)
        scale = player.health_scale
        scaled = player.is_health_scaled
    finally:
        await player.set_health_scale(original_scale)
        await player.set_health_scaled(original_scaled)

    return {"scale": scale, "scaled": scaled}


@case("player_distances")
async def player_distances(event: Any, data: Dict[str, Any]) -> Any:
    from bridge import server

    player = event.player
    original_view_distance = player.view_distance
    original_simulation_distance = player.simulation_distance
    try:
        await player.set_view_distance(3)
        await player.set_simulation_distance(2)
        await server.after(1)
        view_distance = player.view_distance
        simulation_distance = player.simulation_distance
        client_view_distance = player.client_view_distance
    finally:
        await player.set_view_distance(original_view_distance)
        await player.set_simulation_distance(original_simulation_distance)

    return {
        "view_distance": view_distance,
        "simulation_distance": simulation_distance,
        "client_view_distance": client_view_distance,
    }


@case("player_client_options")
async def player_client_options(event: Any, data: Dict[str, Any]) -> Any:
    player = event.player
    resource_pack_status = player.resource_pack_status
    return {
        "allowing_server_listings": player.is_allowing_server_listings,
        "chat_colors_enabled": player.is_chat_colors_enabled,
        "text_filtering_enabled": player.is_text_filtering_enabled,
        "chat_visibility": player.chat_visibility.name,
        "main_hand": player.main_hand.name,
        "particle_visibility": player.particle_visibility.name,
        "skin_parts": player.skin_parts,
        "resource_pack_status": resource_pack_status.name if resource_pack_status else None,
        "has_resource_pack": player.has_resource_pack,
    }


@case("player_resource_pack_controls")
async def player_resource_pack_controls(event: Any, data: Dict[str, Any]) -> Any:
    from bridge import BridgeError

    player = event.player
    pack_id = "66ae4e5e-c45b-4c79-8b78-65e6a10d2fd0"
    invalid_hash_rejected = False
    try:
        await player.set_resource_pack("http://127.0.0.1:1/pjb-test-pack.zip")
        try:
            await player.add_resource_pack(pack_id, "http://127.0.0.1:1/pjb-test-pack.zip", "not-a-sha1")
        except BridgeError:
            invalid_hash_rejected = True
        await player.add_resource_pack(pack_id, "http://127.0.0.1:1/pjb-test-pack.zip", "a" * 40)
        await player.remove_resource_pack(pack_id)
        await player.add_resource_pack(pack_id, "http://127.0.0.1:1/pjb-test-pack.zip", "a" * 40)
    finally:
        await player.remove_resource_packs()
    return {"completed": True, "invalid_hash_rejected": invalid_hash_rejected}


@case("player_cookie")
async def player_cookie(event: Any, data: Dict[str, Any]) -> Any:
    from bridge import NamespacedKey

    player = event.player
    key = NamespacedKey("pyjavabridge", "integration_cookie")
    await player.store_cookie(key, b"\x00\x7f\x80\xff")
    return {"stored": True}


@case("player_current_input")
async def player_current_input(event: Any, data: Dict[str, Any]) -> Any:
    return event.player.current_input


@case("player_movement_speeds")
async def player_movement_speeds(event: Any, data: Dict[str, Any]) -> Any:
    player = event.player
    return {
        "walk_speed": player.walk_speed,
        "fly_speed": player.fly_speed,
        "is_gliding": player.is_gliding,
        "is_swimming": player.is_swimming,
    }


@case("player_spectator_target")
async def player_spectator_target(event: Any, data: Dict[str, Any]) -> Any:
    from bridge import EntityType, GameMode, Location

    player = event.player
    world = player.world
    original_mode = player.game_mode
    original_target = player.spectator_target
    entity = None
    try:
        player.game_mode = GameMode.SPECTATOR
        location = player.location
        entity = await world.spawn_entity(
            Location(location.x + 2, location.y, location.z, world=world),
            EntityType.ARMOR_STAND,
        )
        await player.set_spectator_target(entity)
        target_uuid = str(player.spectator_target.uuid)
        expected_uuid = str(entity.uuid)
    finally:
        if player.game_mode == GameMode.SPECTATOR:
            await player.set_spectator_target(
                original_target if original_mode == GameMode.SPECTATOR else None
            )
        player.game_mode = original_mode
        if entity is not None:
            await entity.remove()

    return {
        "target_uuid": target_uuid,
        "expected_uuid": expected_uuid,
        "restored_mode": player.game_mode.name,
        "original_mode": original_mode.name,
    }


@case("player_list_order")
async def player_list_order(event: Any, data: Dict[str, Any]) -> Any:
    player = event.player
    original_order = player.player_list_order
    try:
        await player.set_player_list_order(42)
        observed_order = player.player_list_order
    finally:
        await player.set_player_list_order(original_order)

    return {"order": observed_order}


@case("player_custom_chat_completions")
async def player_custom_chat_completions(event: Any, data: Dict[str, Any]) -> Any:
    player = event.player
    prefix = "pjb:test:"
    try:
        await player.set_custom_chat_completions([prefix + "base"])
        await player.add_custom_chat_completions([prefix + "added"])
        await player.remove_custom_chat_completions([prefix + "base"])
    finally:
        await player.set_custom_chat_completions([])

    return {"updated": True}


@case("player_idle_duration")
async def player_idle_duration(event: Any, data: Dict[str, Any]) -> Any:
    player = event.player
    before = player.idle_duration_seconds
    await player.reset_idle_duration()
    immediately_after_reset = player.idle_duration_seconds
    await asyncio.sleep(0.2)
    elapsed_after_reset = player.idle_duration_seconds
    return {
        "before": before,
        "immediately_after_reset": immediately_after_reset,
        "elapsed_after_reset": elapsed_after_reset,
    }


@case("player_reset_inventory")
async def player_reset_inventory(event: Any, data: Dict[str, Any]) -> Any:
    inventory = event.player.inventory
    before = await _snapshot(event.player)
    await inventory.clear()
    after = await _snapshot(event.player)
    return {"before": before, "after": after}


@case("player_add_stack")
async def player_add_stack(event: Any, data: Dict[str, Any]) -> Any:
    from bridge import ItemBuilder

    item = ItemBuilder(material(str(data["material"]))).amount(int(data["amount"])).build()
    leftover = await event.player.inventory.add_item(item)
    leftover_amount = 0
    if isinstance(leftover, dict):
        for value in leftover.values():
            leftover_amount += int(getattr(value, "amount", 0))
    return {"leftover": leftover_amount, "snapshot": await _snapshot(event.player)}


@case("player_fill_storage")
async def player_fill_storage(event: Any, data: Dict[str, Any]) -> Any:
    from bridge import ItemBuilder

    inventory = event.player.inventory
    stone = ItemBuilder("STONE").amount(64).build()
    for slot in range(36):
        await inventory.set_item(slot, stone)
    leftover = await inventory.add_item(ItemBuilder("DIAMOND").build())
    leftover_amount = 0
    if isinstance(leftover, dict):
        for value in leftover.values():
            leftover_amount += int(getattr(value, "amount", 0))
    return {"leftover": leftover_amount, "snapshot": await _snapshot(event.player)}


@case("player_give_metadata_item")
async def player_give_metadata_item(event: Any, data: Dict[str, Any]) -> Any:
    from bridge import ItemBuilder

    item = ItemBuilder("DIAMOND_SWORD").amount(1).name("PJB Test Blade")
    item.lore("Line one", "Line two").enchant("sharpness", 3).unbreakable()
    await event.player.inventory.add_item(item.build())
    return {"snapshot": await _snapshot(event.player)}


@case("player_invalid_slot")
async def player_invalid_slot(event: Any, data: Dict[str, Any]) -> Any:
    from bridge import BridgeError, ItemBuilder

    error = None
    try:
        await event.player.inventory.set_item(-1, ItemBuilder("DIAMOND").build())
    except BridgeError as exc:
        error = {"type": type(exc).__name__, "message": str(exc)}
    return {"error": error, "snapshot": await _snapshot(event.player)}
