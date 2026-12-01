# Section: extensions

Covers the 27 modules in `bridge/extensions/` and docs `docs/src/extensions/*.md`. Rule: extensions may use only the public API. Large extensions are packages; small ones are single files.

## Layering violations found and fixed

- `dungeon.py`, `schematic.py`: called the private `_connection` with the `region` target for `pasteOperations` / `restoreBlocks`. Fixed: `World.paste_blocks(operations)` and `World.restore_blocks(originals)` are public (`a0e8639`).
- `npc.py`: subscribed to raw bridge events through the private `_connection` and imported `bridge.connection`. Fixed: public `bridge.subscribe_event(name, handler)` (`acfb876`).

## async_task migration (public methods)

- Result-returning, now plain `async def` awaited by callers: `NPC.spawn`, `NPC.move_to`.
- Fire-and-forget, now a synchronous method that calls `bridge.spawn(coro)`: `NPC.follow_path`, `NPC.remove`, `Dungeon.paste`, `Dungeon.paste_all`, `Dungeon.complete`, `Dungeon.destroy`, `Schematic.paste`, `Schematic.restore`, `VisualEffect.trigger`.
- Still on `@async_task` (private helper, deferred): `Dungeon._fill_loot`. Its first parameter is not `self`, so it needs its own migration.

## Remaining violation

- `@async_task` (from `bridge.types`) is used in `npc.py`, `dungeon.py`, `schematic.py`, `visual_effect.py`. It is an internal decorator, and its contract ("callers can await the result or ignore it") is the ambiguous pattern the await rule replaces. Migration: a method that is fire-and-forget becomes a plain synchronous method that schedules its own work and returns `None`; a method whose result matters becomes an `async def` that is awaited. Each `@async_task` method needs that decision before it is changed.

## Work items

1. Classify each `@async_task` method (fire-and-forget vs result-returning) and migrate it.
2. After migration, remove the `async_task` import from extensions. Keep the decorator internal in `bridge.types`.
3. Classify all 27 extension modules' public classes with the same classifier used for core sections; fix setters that are awaitable and state-style `set_*` methods.
4. Decide package vs single file for each extension by size (dungeon, schematic, npc are the largest).

## Classifier pass (done)

- Awaitable setters in extensions: none remaining.
- `NPC.set_range` converted to a `range` property with an acknowledged setter (`8e6bab3`).
- Remaining `set_*` methods are keyed store operations that take a player or key (`Bank.set_balance`, `ManaStore.set_max_mana` / `set_regen_rate` / `set_mana_store`, `Levels.set_xp` / `set_level`). A property cannot take the key, so they stay methods.
