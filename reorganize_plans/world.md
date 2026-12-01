# Section: world

Covers the `World` class (`wrappers.py`) and its docs (`docs/src/world/world.md`, `location.md`, `block.md`, `chunk.md`, `vector.md`).

## Classification (from source)

- Properties (sync getters): `time`, `world_time`, `difficulty`, `spawn_location`, `full_time`, `has_storm`, `is_thundering`, `weather_duration`, `thunder_duration`, `players`, `entities`, `seed`, `pvp`, `game_rules`, `world_border`, `name`, `uuid`, `environment`.
- Property setters: acknowledged sync calls (done: `b2a59bf`). Code after the assignment can rely on the new value.
- Awaitable actions (return a value): `block_at`, `chunk_at`, `spawn_entity`, `spawn`, `spawn_particle`, `play_sound`, `strike_lightning`, `strike_lightning_effect`, `create_explosion`, `set_game_rule`.
- Sync helpers: `entities_near`, `get_game_rule`, `get_highest_block_at`, `generate_tree`, `get_nearby_entities`, `batch_spawn`, `ray_trace`.
- Other or unclear: `at_time`, `set_block`, `fill`, `replace`, `fill_sphere`, `fill_cylinder`, `fill_line`, `particle_line`, `particle_sphere`, `particle_cube`, `particle_ring`, `spawn_at_player`, `spawn_projectile`, `spawn_with_nbt`, `blocks_near`, `find_entities`, `get_chunk_at_async`, `async_fill`, `async_replace`.

## Decisions

1. **One name per concept.**
   - Nearby entity queries: keep `entities_near(center, radius)`. Remove `get_nearby_entities` and `find_entities` after checking their signatures match; they are the same query.
   - Nearby block queries: keep `blocks_near`. Remove nothing until its signature is checked against `get_highest_block_at` (different query: highest block at a column; keep).
   - Chunk access: keep `chunk_at`. Remove `get_chunk_at_async`; the awaitable `chunk_at` already covers it.
2. **No `_async` suffix.** Awaitable methods are awaitable by their call form (`await world.fill(...)`). `async_fill` and `async_replace` are renamed to `fill` and `replace` where those are sync today, or removed where the plain name already is awaitable. Check each pair before renaming.
3. **Actions that return nothing** and that no later line depends on are fire-and-forget (no `await`): `play_sound`, `particle_*`, `particle_line`, `spawn_particle`. Actions whose result matters (`spawn`, `spawn_entity`, `create_explosion`, `fill`, `replace`, `set_block`) are awaitable.
4. **Time and weather.** `time` (game time) and `full_time` (total ticks) and `world_time` are three names for two concepts. Keep `time` (day-cycle tick, the common meaning) and `full_time`. Remove `world_time` after checking that it returns the same value as `time`.
5. **Setters acknowledge.** Every property setter (`time`, `difficulty`, `pvp`, `world_border`, `has_storm`, `thunder_duration`, ...) blocks until applied. Done.

## Open items

- Verify each "remove" against the Java side (is the Java handler used by any other name?).
- Confirm `at_time` semantics before deciding (possibly a context manager, not an action).
- Docs: rewrite `docs/src/world/world.md` for the final names; add a table of properties vs actions.

## Applied

- Removed `get_chunk_at_async`; `chunk_at` is the awaitable loader.
- Renamed `get_nearby_entities` (box query) to `entities_in_box`. `entities_near` (radius) and `find_entities` (filtered radius) remain.
- Renamed `async_fill` / `async_replace` to `fill_over_ticks` / `replace_over_ticks`. The plain `fill` / `replace` remain awaitable single-call actions.
- Callers, stubs, and docs updated.
- Resolved: `world_time` removed. `time` returns `WorldTime`, which compares equal to its tick count and converts with `int()`. Docs renamed to `time`.
