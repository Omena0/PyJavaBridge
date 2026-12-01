# Section: effects

Covers `Effect`, `Potion`, `Attribute`, `Advancement`, `Firework`, `TextComponent`, `BookBuilder` (`wrappers.py`) and docs `docs/src/effects/*.md`.

## Findings (from source)

- `Attribute`: `base_value` is a property plus its setter (intended). Its other methods are sync.
- `Effect` (9 definitions): 2 awaitable (round trip), 7 classmethods/helpers that build a local effect or delegate. Classmethods `apply` take the player and return the applied effect.
- `Advancement` (3): `grant` / `revoke` are classmethods that round-trip to the server; `progress`-style reads are sync.
- `Potion` (3), `Firework` (1): small value types.
- `TextComponent` (14) and `BookBuilder` (5): builder-style, no bridge round trip of their own (same pattern as `ItemBuilder`).

## Decisions

1. **Round-trip actions are awaitable** (`Advancement.grant`, `Effect.apply` when it sends to the player). Local builders and value types stay plain calls.
2. **Effect state is a property** with an acknowledged setter (`duration`, `amplifier`), never a `set_*` method.
3. **Classmethods for constructors on the player** (`Effect.apply(player, ...)`, `Advancement.grant(player, key)`) keep the player first. No change.
4. **`TextComponent` and `BookBuilder` follow the `ItemBuilder` pattern**: each step returns the builder. No change beyond docs.

## Work items

1. Confirm `Effect.apply` and `Attribute.apply` return values match their docs.
2. Check `docs/src/effects/*.md` for `await` on local builders and remove it.
3. Verify `Advancement.grant` / `revoke` call sites in docs use `await` only where they return a result.

## Results

- Done: `Attribute.apply` now sets `base_value` through the acknowledged property setter and returns `None`.
- Done: `Effect.apply`, `Potion.apply`, and `Attribute.apply` are plain calls (no `await`). 15 doc call sites updated.
- Confirmed: `Firework.launch`, `Advancement.grant`, and `Advancement.revoke` round-trip and return a value, so `await` stays.
- Open: `Effect.with_duration` / `with_amplifier` return a local `Effect` when the effect is not server-bound, but an awaitable when it is. Pick one: return the local value in both cases, or split into a sync local method and an awaitable server method.
