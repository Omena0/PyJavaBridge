# Section: helpers

Covers `helpers.py` (`ConsolePlayer`, `Sidebar`, `Config`, `State`, `Cooldown`, `Hologram`, `ActionBarDisplay`, `BossBarDisplay`, `BlockDisplay`, `ItemDisplay`, `Menu`, `MenuItem`, `Paginator`) and docs `docs/src/helpers/*.md`.

Per the layering rule, helpers are part of the core module and may use internals.

## Findings (from source)

- Every helper method is synchronous and local. No helper round-trips to Java through `await`, so the await rule needs no change here.
- `Config` has typed getters `get_int`, `get_float`, `get_bool`, `get_list` with defaults. These are consistent; keep them.
- `Paginator.set_page_item` takes arguments and is an action, not a property assignment. Keep.
- `Hologram`, `BossBarDisplay`, `BlockDisplay`, `ItemDisplay` have property-plus-setter pairs (`billboard`, `text`, `color`, ...). Intended.

## Duplicates across modules (resolved by inspection)

Checked method sets against the source:

- `Sidebar`, `Menu`, `ActionBarDisplay` exist only in `helpers.py`. `wrappers.py` has no such classes. Not duplicates.
- `BossBar` (`wrappers.py`) is the raw Bukkit boss-bar proxy: `create`, `title`, `add_player`, `remove_player`, plus shared `color`, `progress`, `style`, `visible`.
- `BossBarDisplay` (`helpers.py`) is the helper layer over that proxy: it creates a `BossBar` and adds `show`, `hide`, `text`, `value`, `max`, and cooldown-linked updates. It uses `BossBar.create` internally.

Decision: this is layering, not duplication. `BossBar` is the low-level proxy and `BossBarDisplay` is the public helper. Keep both. Name the helper's public methods consistently with the proxy where they overlap (`color`, `progress`, `style`, `visible` already match).

## Work items

1. Done: duplicate pairs compared; the only overlap is the intended proxy/helper layering of `BossBar` and `BossBarDisplay`.
2. No class needs to become internal.
3. Update `docs/src/helpers/*.md` and `docs/src/ui/*.md` to the canonical names.
4. Add tests for the canonical classes.

## Layering violation found

- `extensions/trade.py` imports `_register_menu_events` and `_open_menus` from `bridge.helpers`. Extensions may use only the public API. Either expose a public menu-event hook (for example `Menu.on_event` / `Menu.open`) or keep the menu wiring inside `helpers.py` and call it from the public `Menu` API. Work item for the next helpers pass.
