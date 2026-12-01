# Section: helpers

Covers `helpers.py` (`ConsolePlayer`, `Sidebar`, `Config`, `State`, `Cooldown`, `Hologram`, `ActionBarDisplay`, `BossBarDisplay`, `BlockDisplay`, `ItemDisplay`, `Menu`, `MenuItem`, `Paginator`) and docs `docs/src/helpers/*.md`.

Per the layering rule, helpers are part of the core module and may use internals.

## Findings (from source)

- Every helper method is synchronous and local. No helper round-trips to Java through `await`, so the await rule needs no change here.
- `Config` has typed getters `get_int`, `get_float`, `get_bool`, `get_list` with defaults. These are consistent; keep them.
- `Paginator.set_page_item` takes arguments and is an action, not a property assignment. Keep.
- `Hologram`, `BossBarDisplay`, `BlockDisplay`, `ItemDisplay` have property-plus-setter pairs (`billboard`, `text`, `color`, ...). Intended.

## Duplicates across modules (main decision)

`helpers.py` and `wrappers.py` define overlapping concepts:

| Concept | helpers.py | wrappers.py |
|---|---|---|
| Sidebar | `Sidebar` | `Sidebar` (scoreboard sidebar) |
| Menu | `Menu`, `MenuItem` | `Menu` |
| Boss bar | `BossBarDisplay` | `BossBar` |
| Action bar | `ActionBarDisplay` | `ActionBarDisplay` |

Decision: one class per concept. Rule: the helper versions are the public API; the `wrappers.py` classes that the helper versions wrap become internal (`_`-prefixed) or are re-exported from the helper. Before removing either side, compare method sets and confirm the helper version covers the wrapper's public methods.

## Work items

1. Compare the duplicate pairs' public methods; list which methods exist on one side only.
2. Choose the canonical class per concept and make the other internal.
3. Update `docs/src/helpers/*.md` and `docs/src/ui/*.md` to the canonical names.
4. Add tests for the canonical classes.
