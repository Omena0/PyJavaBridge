# Section: display

Covers `Hologram`, `BlockDisplay`, `ItemDisplay` (`helpers.py`) and docs `docs/src/display/*.md`.

## Findings

- Property + setter pairs (`billboard`, `see_through`, `shadowed`, `alignment`, `line_width`, `background`) are intended. Eight setters that called through entity proxies (`self._entity._call(...)`) were still awaitable and are now acknowledged sync calls (`85c8b64`).
- `remove` (and `destroy` where present) is an action with no return value: fire-and-forget, plain call, no `await`.
- Movement and spawn are awaitable only where they return a value.

## Decisions

1. Display state is always a property with an acknowledged setter.
2. `remove()` is a plain call (fire-and-forget). Check that docs do not `await` it.
3. Keep the three display classes separate: a hologram, a block display, and an item display are different entity types.

## Work items

1. Check `docs/src/display/*.md` for `await` on `remove()` and on setters; remove as needed.
2. Confirm `Hologram` and `BlockDisplay`/`ItemDisplay` expose the same spawn/move signature (shared `billboard`, `shadowed`, ...) or document the difference.
