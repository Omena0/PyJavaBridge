# Section: core-server

Covers: `Server` (`server`), `Event` (`event`), `Entity` (`entity`), `Player` (`player`), and the shared rules they depend on. Source: `wrappers.py`, `api.py`. Inventory: `reorganize_plans/inventory.md`.

## Rules applied

1. **State is a property, not `set_*`.** If a value has a getter, it is a property with a setter. `set_*` methods are removed where a property exists.
   - Remove: `Player.set_health`, `set_food_level`, `set_walk_speed`, `set_fly_speed`, `set_xp`, `set_level`, `set_game_mode`, `set_scoreboard`, `set_op`, `set_name`, `set_type`, `set_range`, `set_prefix`, `set_suffix`, `set_lore`, `set_item`, `set_max_mana`, `set_regen_rate`, `set_persistent_data` (where the property exists).
   - Keep as actions (they do more than assign): `set_tab_list_header_footer` (sets two values atomically), `set_sign_line`, `set_sign_back_line`, `set_page_item`, `set_statistic`, `set_game_rule`, `set_permissions`, `set_request_data`, `set_resource_pack`, `set_mana_store`, `set_volume`, `set_mute`.
2. **Action is a method.** Verbs that change world or player state take arguments and return the result of the action.
3. **`await` means wait for the result; no `await` means fire-and-forget.**
   - A call that returns a value is awaitable (`value = await obj.method()`).
   - A fire-and-forget action returns `None` immediately and is called without `await` (`player.send_message("hi")`).
   - Property setters are never fire-and-forget: they block until the server or client has applied the value, so the next line can rely on it (`player.health = 20`).
   - Calls that must run on the next tick (`Server.flush`, `Server.after`) are awaitable.
4. **One name per concept across types.** `Entity.teleport` and `Player.teleport` share one signature. `Server.scoreboard_manager` and `Player.scoreboard` are reconciled: `Player.scoreboard` is the per-player board, `Server.scoreboard_manager` stays server-level.
5. **Overloads are not a name clash.** `Entity.target` appears three times in the inventory: one getter and two setter overloads. Keep one property with a documented union type.
6. **Event subclasses expose only what the event carries.** `Event.cancel`, `Event.world`, `Event.location`, and the event-specific fields stay. No event exposes internals.

## Decisions by name

| Name | Decision | Reason |
|---|---|---|
| `Server.execute`, `Server.broadcast` | keep, sync | fire-and-forget |
| `Server.after`, `Server.flush` | keep, async | wait for a tick |
| `Server.tps`, `Server.mspt`, `Server.queue_len`, `Server.last_tick_time` | keep, sync property | local state |
| `Server.get_advancement` | keep, sync | local lookup |
| `Server.create_boss_bar`, `Server.boss_bars` | keep | |
| `Server.scoreboard_manager` | keep | server-level scoreboard |
| `Server.save_structure`, `load_structure`, `delete_structure`, `structures` | keep | |
| `Server.create_world`, `unload_world` | keep, async | world load/unload takes ticks |
| `Entity.target` | keep one property (union type) | fixes 3 overloads |
| `Entity.spawn`, `Entity.remove` | keep | |
| `Entity.pathfind_to`, `stop_pathfinding` | keep, async | route computation waits on the client/server |
| `Entity.damage` | keep, sync | fire-and-forget |
| `Player.send_message`, `chat`, `kick` | keep, sync | fire-and-forget |
| `Player.health`, `food_level`, `level`, `exp`, `walk_speed`, `fly_speed` | keep as properties | |
| `Player.set_*` listed in rule 1 | remove | replaced by property setters |
| `Player.tab_list_name`, `tab_list_header`, `tab_list_footer` | keep properties | |
| `Player.close_inventory` | keep | |

## Work items

1. Confirm each "remove" by checking the getter exists in `wrappers.py` (rule 1 applies only when it does).
2. Replace the removed `set_*` methods with property setters; update callers in `api.py`, `extensions/*.py`, and `client_mod`.
3. Add async where rule 3 applies; keep the sync wrapper path unchanged.
4. Rewrite the docs pages for Server, Event, Entity, Player.
5. Add executable doc examples and tests for each changed name.

## Open gaps found by the docs audit

- `Objective` score: docs use `getScore` / `setScore` and an assignable `score` attribute. The code has `get_score(entry)` only. Java has no `setScore` handler by name; Bukkit `Score` has `setScore`, so confirm reflection support before adding `set_score`.
- `Server.get_player(name)` is documented in `getting_started/decorators.md` and `getting_started/...`, but not implemented. Either add a sync lookup backed by Java or document `server.players` filtering.
- `ManaStore.set_regen` (docs `extensions/mana.md`) has no matching property; decide property name (`regen_rate` exists in code).
