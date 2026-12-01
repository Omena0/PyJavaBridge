# Section: ui

Covers `Menu`, `MenuItem`, `Sidebar`, `ActionBarDisplay`, `BossBarDisplay`, `BossBar`, `Scoreboard`, `Objective`, `Team` (`wrappers.py`) and docs `docs/src/ui/*.md`.

## Applied

- `Team.prefix`, `Team.suffix`, `Objective.display_name` are properties with synchronous getters and acknowledged setters. The `set_*` methods are removed; 8 call sites in docs and code updated.
- `Team.color`, `Objective.display_slot` were already properties with acknowledged setters.

## Decisions

1. State is a property with an acknowledged setter. Action methods keep their verb names (`add_player`, `remove_player`, `add_entry`, `remove_entry`).
2. Lookups keep their `get_` names and stay synchronous (`Scoreboard.get_team`, `Scoreboard.get_objective`, `Objective.get_score`), since they return a handle or a value without changing state.
3. `BossBar` titles, progress, color, style, and visibility are properties (a dup pair each, intended).

## Open items

- `Scoreboard` has 5 awaitable methods and 3 sync. Check each awaited method changes state (awaitable) versus reads (sync) and fix mismatches.
- `Menu` and `Sidebar` docs: rewrite for the final names.
