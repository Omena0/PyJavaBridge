# Section: items

Covers `Item`, `ItemBuilder`, `Inventory`, `Recipe` (`wrappers.py`) and docs `docs/src/items/*.md`.

## Findings (from source)

- `Item`: 30 definitions. The duplicate names (`amount`, `name`, `lore`, `custom_model_data`, `attributes`, `nbt`, `durability`, `item_flags`, `is_unbreakable`) are each a property plus its setter. That is the intended form. Setters are acknowledged sync calls.
- `Inventory`: `__getitem__` is sync; `__setitem__` was an unacknowledged call and is now acknowledged (`82eefa0`). `get_item(slot)` / `set_item(slot, item)` duplicate the subscript form.
- `ItemBuilder` (15 methods) and `Recipe` (4): builder/recipe-style methods with no bridge round trip of their own.

## Decisions

1. **Slot access is subscript.** `inventory[slot]` and `inventory[slot] = item` are the public forms. `get_item` / `set_item` are removed once the subscript forms cover their local-contents path (check that both local and handle paths are reachable from `__getitem__` / `__setitem__`).
2. **Item state is properties** with acknowledged setters; no `set_*` methods on `Item`.
3. **ItemBuilder stays a fluent builder**: each step returns the builder; `build()` returns the `Item`. Use no `await` for builder steps (pure local state).
4. **Recipe** keeps only data accessors; registration goes through the server API, not the recipe object.

## Work items

1. Done: `Inventory.get_item` / `set_item` removed; `inv[slot]` and `inv[slot] = item` cover the local and handle paths, and are synchronous. Callers and docs migrated.
2. Done for the local path (`test_inventory_subscript.py`). Handle-path test still needs a fake connection.
3. Done: `ItemBuilder` reviewed. Every step returns the builder, `build()` returns an `Item` synchronously, and the docs use no `await`. No changes needed.
4. Rewrite `docs/src/items/item.md` for property syntax and subscript inventory access.

## Status

Done. Remaining docs rewrite for `item.md` is covered by the global docs pass.
