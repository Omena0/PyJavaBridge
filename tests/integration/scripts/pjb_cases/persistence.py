"""Config/State/Cooldown/PDC functional cases.

The Node harness verifies persistence by reading the real files on disk, and
verifies cooldown timing from the returned real-time sequence.
"""

from __future__ import annotations

from typing import Any, Dict

from .registry import case


@case("config_roundtrip")
async def config_roundtrip(event: Any, data: Dict[str, Any]) -> Any:
    """Set nested config values, save, and reload from disk via the public API."""
    from bridge import Config

    name = str(data["name"])
    cfg = Config(name, defaults={"seed": "default"}, format="json")
    cfg.set("nested.value", int(data["number"]))
    cfg.set("nested.text", str(data["text"]))
    cfg.save()
    reloaded = Config(name, defaults={"seed": "default"}, format="json")
    return {
        "path": cfg.path,
        "seed": reloaded.get("seed"),
        "number": reloaded.get_int("nested.value"),
        "text": reloaded.get("nested.text"),
        "missing": reloaded.get("nested.absent", "fallback"),
    }


@case("config_delete")
async def config_delete(event: Any, data: Dict[str, Any]) -> Any:
    """Delete a saved key, save, and confirm it is gone after reload."""
    from bridge import Config

    name = str(data["name"])
    cfg = Config(name, format="json")
    cfg.set("keep", "yes")
    cfg.set("remove", "no")
    cfg.save()
    deleted = cfg.delete("remove")
    cfg.save()
    reloaded = Config(name, format="json")
    return {
        "path": cfg.path,
        "deleted": deleted,
        "keep": reloaded.get("keep"),
        "remove": reloaded.get("remove", "ABSENT"),
    }


@case("state_roundtrip")
async def state_roundtrip(event: Any, data: Dict[str, Any]) -> Any:
    """Write state, save, and load it from disk through a new State instance."""
    from bridge import State

    name = str(data["name"])
    st = State(name)
    st.update({"count": int(data["count"]), "label": str(data["label"])})
    st.save()
    loaded = State(name)
    return {
        "path": st.path,
        "count": loaded.get("count"),
        "label": loaded.get("label"),
        "missing": loaded.get("absent", "fallback"),
    }


@case("cooldown_sequence")
async def cooldown_sequence(event: Any, data: Dict[str, Any]) -> Any:
    """Exercise allow -> deny -> expire -> allow and an explicit reset."""
    from bridge import Cooldown, server

    p = event.player
    cd = Cooldown(float(data.get("seconds", 1.0)))
    first = cd.check(p)
    second = cd.check(p)
    remaining = cd.remaining(p)
    await server.after(int(data.get("wait_ticks", 25)))
    third = cd.check(p)
    cd.reset(p)
    remaining_after_reset = cd.remaining(p)
    fourth = cd.check(p)
    return {
        "first": first,
        "second": second,
        "remaining_positive": remaining > 0.0,
        "third": third,
        "fourth": fourth,
        "remaining_after_reset": remaining_after_reset,
        "after_check_remaining_positive": cd.remaining(p) > 0.0,
    }



@case("typed_pdc_roundtrip")
async def typed_pdc_roundtrip(event: Any, data: Dict[str, Any]) -> Any:
    """Round-trip scalar, array, and nested-container PDC values."""
    from bridge import NamespacedKey, PDCType, server, Material

    player = event.player
    token = str(data.get("token", "typed_pdc")).lower().replace("-", "_")
    player_cases = [
        ("byte", PDCType.BYTE, 127),
        ("short", PDCType.SHORT, 32767),
        ("integer", PDCType.INTEGER, 2147483647),
        ("long", PDCType.LONG, 1234567890123),
        ("float", PDCType.FLOAT, 1.25),
        ("double", PDCType.DOUBLE, 1.234567890123),
        ("string", PDCType.STRING, "persistent-value"),
        ("byte_array", PDCType.BYTE_ARRAY, [1, -2, 127]),
        ("integer_array", PDCType.INTEGER_ARRAY, [1, -2, 2147483647]),
        ("long_array", PDCType.LONG_ARRAY, [1, -2, 1234567890123]),
        ("container", PDCType.TAG_CONTAINER, {
            "pjb_test:score": {"type": "INTEGER", "value": 12},
            "pjb_test:nested": {
                "pjb_test:label": {"type": "STRING", "value": "deep"},
            },
        }),
        ("container_array", PDCType.TAG_CONTAINER_ARRAY, [
            {"pjb_test:name": {"type": "STRING", "value": "first"}},
            {"pjb_test:nested": {
                "pjb_test:count": {"type": "INTEGER", "value": 2},
            }},
        ]),
    ]

    player_values = {}
    player_has = {}
    for suffix, value_type, value in player_cases:
        key = NamespacedKey("pjb_test", f"{token}/{suffix}")
        await player.set_persistent_data_value(key, value_type, value)
        player_values[suffix] = player.get_persistent_data_value(key, value_type)
        player_has[suffix] = player.has_persistent_data_value(key, value_type)

    mismatch_key = NamespacedKey("pjb_test", f"{token}/integer")
    mismatch_has = player.has_persistent_data_value(mismatch_key, PDCType.STRING)
    mismatch_value = player.get_persistent_data_value(mismatch_key, PDCType.STRING)
    string_map_value = player.persistent_data.get(f"pjb_test:{token}/string")

    invalid_range_rejected = False
    invalid_key = NamespacedKey("pjb_test", f"{token}/invalid_range")
    try:
        await player.set_persistent_data_value(invalid_key, PDCType.BYTE, 128)
    except Exception:
        invalid_range_rejected = True
    invalid_value_stored = player.has_persistent_data_value(invalid_key, PDCType.BYTE)

    invalid_array_rejected = False
    invalid_array_key = NamespacedKey("pjb_test", f"{token}/invalid_byte_array")
    try:
        await player.set_persistent_data_value(invalid_array_key, PDCType.BYTE_ARRAY, [1, 128])
    except Exception:
        invalid_array_rejected = True
    invalid_array_stored = player.has_persistent_data_value(invalid_array_key, PDCType.BYTE_ARRAY)

    x, y, z = int(data["x"]), int(data["y"]), int(data["z"])
    world = await server.world(str(data.get("world", "world")))
    await world.set_block(x, y, z, Material.CHEST)
    block = await world.block_at(x, y, z)
    block_long_key = NamespacedKey("pjb_test", f"{token}/block_long")
    block_string_key = NamespacedKey("pjb_test", f"{token}/block_string")
    block_array_key = NamespacedKey("pjb_test", f"{token}/block_array")
    await block.set_persistent_data_value(block_long_key, PDCType.LONG, 1234567890123)
    await block.set_persistent_data_value(block_string_key, PDCType.STRING, "block-value")
    await block.set_persistent_data_value(block_array_key, PDCType.BYTE_ARRAY, [4, -5, 6])
    block_values = {
        "long": block.get_persistent_data_value(block_long_key, PDCType.LONG),
        "string": block.get_persistent_data_value(block_string_key, PDCType.STRING),
        "array": block.get_persistent_data_value(block_array_key, PDCType.BYTE_ARRAY),
    }
    block_has = {
        "long": block.has_persistent_data_value(block_long_key, PDCType.LONG),
        "string": block.has_persistent_data_value(block_string_key, PDCType.STRING),
        "array": block.has_persistent_data_value(block_array_key, PDCType.BYTE_ARRAY),
    }

    block_string_map_value = block.persistent_data.get(str(block_string_key))

    for suffix, value_type, _ in player_cases:
        await player.remove_persistent_data(NamespacedKey("pjb_test", f"{token}/{suffix}"))
    await block.remove_persistent_data(block_long_key)
    await block.remove_persistent_data(block_string_key)
    await block.remove_persistent_data(block_array_key)
    await world.set_block(x, y, z, Material.AIR)

    return {
        "player_values": player_values,
        "player_has": player_has,
        "mismatch_has": mismatch_has,
        "mismatch_value": mismatch_value,
        "string_map_value": string_map_value,
        "invalid_range_rejected": invalid_range_rejected,
        "invalid_value_stored": invalid_value_stored,
        "invalid_array_rejected": invalid_array_rejected,
        "invalid_array_stored": invalid_array_stored,
        "block_values": block_values,
        "block_has": block_has,
        "block_string_map_value": block_string_map_value,
        "block_reset": str((await world.block_at(x, y, z)).type),
    }


@case("world_pdc_roundtrip")
async def world_pdc_roundtrip(event: Any, data: Dict[str, Any]) -> Any:
    """Round-trip and remove a world-level typed persistent value."""
    from bridge import NamespacedKey, PDCType, server

    world = await server.world(str(data.get("world", "world")))
    key = NamespacedKey("pjb_test", f"world_pdc/{data['token']}")
    try:
        await world.set_persistent_data_value(key, PDCType.STRING, "winter")
        value = world.get_persistent_data_value(key, PDCType.STRING)
        has_before_remove = world.has_persistent_data_value(key, PDCType.STRING)
    finally:
        await world.remove_persistent_data_value(key)

    return {
        "value": value,
        "has_before_remove": has_before_remove,
        "has_after_remove": world.has_persistent_data_value(key, PDCType.STRING),
    }
