---
title: Datapack
subtitle: Register data-driven content (models, advancements, predicates, tags)
---

# Datapack

The `Datapack` class lets you register data-driven Minecraft content programmatically at runtime. This includes models, advancements, predicates, world generation, tags, and more — all without creating physical datapack files.

---

## Getting a Datapack instance

```python
datapack = Datapack()
```

Each script gets its own `Datapack` instance. Registered entries are namespaced to your script.

---

## Register methods

All `register_*` methods return a handle (string) that can be used to reference the entry later. They are synchronous and fire-and-forget.

### register_model

```python
datapack.register_model(
    name: str,
    parent: str | None = None,
    textures: dict[str, str] | None = None,
    elements: list[dict] | None = None,
    display: dict | None = None,
    overrides: list[dict] | None = None,
) -> str
```

Register a custom item/block model.

```python
handle = datapack.register_model(
    "custom_sword",
    parent="item/handheld",
    textures={"layer0": "minecraft:item/diamond_sword", "layer1": "minecraft:item/enchanted_golden_apple"},
    display={"thirdperson_righthand": {"rotation": [0, 90, 55], "translation": [0, 2, 0], "scale": [0.68, 0.68, 0.68]}},
)
# Use the handle in ItemBuilder: ItemBuilder().model(handle)
```

### register_advancement

```python
datapack.register_advancement(
    name: str,
    display: dict,
    criteria: dict[str, dict],
    parent: str | None = None,
    rewards: dict | None = None,
) -> str
```

Register a custom advancement.

```python
handle = datapack.register_advancement(
    "first_diamond",
    display={
        "title": {"text": "Diamonds!", "color": "aqua"},
        "description": {"text": "Found your first diamond"},
        "icon": {"item": "minecraft:diamond"},
        "frame": "task",
        "show_toast": True,
        "announce_to_chat": True,
    },
    criteria={"found_diamond": {"trigger": "minecraft:inventory_changed", "conditions": {"items": [{"items": ["minecraft:diamond"]}]}}},
)
```

### register_predicate

```python
datapack.register_predicate(name: str, predicate: dict) -> str
```

Register a predicate for use in loot tables, advancements, etc.

```python
handle = datapack.register_predicate("has_diamond_sword", {
    "condition": "minecraft:entity_properties",
    "entity": "this",
    "predicate": {"equipment": {"mainhand": {"items": ["minecraft:diamond_sword"]}}}
})
```

### register_tag

```python
datapack.register_tag(registry: str, name: str, entries: list[str], replace: bool = False) -> str
```

Register a tag for a registry (blocks, items, entities, etc.).

```python
# Item tag
datapack.register_tag("item", "my_mod:custom_gems", ["minecraft:diamond", "minecraft:emerald"])

# Block tag
datapack.register_tag("block", "my_mod:placeable_on", ["minecraft:stone", "minecraft:dirt"])
```

> **Note:** `register_tag` currently has a known issue where tags may not be recognized by all systems. Prefer creating physical tag files in your datapack for production use.

### register_worldgen

```python
datapack.register_worldgen(type: str, name: str, config: dict) -> str
```

Register world generation features (configured features, placed features, biomes, etc.).

```python
handle = datapack.register_worldgen(
    "placed_feature",
    "my_mod:ore_diamond_large",
    {
        "feature": "minecraft:ore",
        "config": {
            "discriminator": "minecraft:ore",
            "targets": [
                {"target": {"predicate_type": "minecraft:tag_match", "tag": "minecraft:stone_ore_replaceables"}, "state": {"Name": "minecraft:diamond_ore"}}
            ],
            "size": 9,
        },
        "placement": [
            {"type": "minecraft:count", "count": 4},
            {"type": "minecraft:in_square"},
            {"type": "minecraft:height_range", "height": {"type": "minecraft:uniform", "min_inclusive": {"absolute": -64}, "max_inclusive": {"absolute": 16}}},
        ],
    }
)
```

> **Note:** `register_worldgen` currently has a known issue where registered worldgen may not generate correctly. Prefer using physical datapack files for worldgen.

### register_registry_entry

```python
datapack.register_registry_entry(registry: str, name: str, entry: dict) -> str
```

Register a generic entry in any data-driven registry (e.g., `trim_pattern`, `trim_material`, `painting_variant`, etc.).

```python
handle = datapack.register_registry_entry("trim_pattern", "my_mod:custom_trim", {
    "asset_id": "my_mod:custom_trim",
    "template_item": "my_mod:custom_trim_smithing_template",
    "description": {"text": "Custom Trim", "translate": "trim_pattern.my_mod.custom_trim"},
})
```

### register_damage_type

```python
datapack.register_damage_type(name: str, damage_type: dict) -> str
```

Register a custom damage type.

```python
handle = datapack.register_damage_type("my_mod:custom_magic", {
    "message_id": "death.attack.my_mod.custom_magic",
    "exhaustion": 0.1,
    "scaling": "by_level",
    "effects": {"death_message_type": "default"},
})
```

### register_chat_type

```python
datapack.register_chat_type(name: str, chat_type: dict) -> str
```

Register a custom chat type for `player.send_message(chat_type="...")`.

```python
handle = datapack.register_chat_type("my_mod:announcement", {
    "chat": {"translation_key": "chat.type.announcement", "params": ["sender", "content"]},
    "narration": {"translation_key": "chat.type.announcement.narrate", "params": ["sender", "content"]},
})
```

---

## apply_all

```python
datapack.apply_all() -> None
```

Commit all registered entries to the server. Call this after registering everything you need. Entries are applied in dependency order (tags first, then models, then advancements, etc.).

```python
datapack = Datapack()
datapack.register_model(...)
datapack.register_advancement(...)
datapack.apply_all()  # All entries become available
```

### Notes

- `apply_all` is synchronous and blocks until the server has processed all entries.
- You can call `apply_all` multiple times; subsequent calls only apply new entries.
- Entries are automatically cleaned up when the script unloads.

---

## Implemented vs. Unimplemented

| Method | Status | Notes |
| ------ | ------ | ----- |
| `register_model` | ✅ Implemented | Works correctly |
| `register_advancement` | ✅ Implemented | Works correctly |
| `register_predicate` | ✅ Implemented | Works correctly |
| `register_tag` | ⚠️ Partially broken | Tags may not be recognized by all systems; use physical tag files |
| `register_worldgen` | ⚠️ Partially broken | Worldgen may not generate; use physical datapack files |
| `register_registry_entry` | ✅ Implemented | Works for most registries |
| `register_damage_type` | ✅ Implemented | Works correctly |
| `register_chat_type` | ✅ Implemented | Works correctly |
| `apply_all` | ✅ Implemented | Commits all pending entries |

---

## Best practices

1. **Use physical datapack files for tags and worldgen** — the runtime registration has known issues with these types.
2. **Call `apply_all()` once** — batch your registrations and apply them together.
3. **Namespace your entries** — use your script/mod ID as a prefix to avoid conflicts.
4. **Handle unload** — entries are automatically removed on script unload, but you can also call `datapack.clear()` manually if needed.
