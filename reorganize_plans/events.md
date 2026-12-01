# Section: events

Covers: the `Event` proxy (`wrappers.py`), the `@event` decorator and event bus (`decorators.py`, `connection.py`), and the event docs (`docs/src/core/event.md`, `docs/src/internals/events_internal.md`).

## Decisions

1. **Handler state is read locally.** `Event.cancelled` reflects the handler's own `cancel()` call immediately, so code after `cancel()` in the same handler sees the new state. The request is written to the socket ahead of the handler's completion, so Java applies the cancel before it finalises the event.
2. **Cancel is an action, not a setter.** `cancel()` stays a method with no return value. It is not fire-and-forget in the ordering sense: it cannot be reordered after completion.
3. **Event attributes are properties.** Each attribute (`player`, `block`, `damage`, `from_location`, ...) is a read-only property. Attributes not present for an event type return `None` rather than a proxy.
4. **Derived attributes use the fields the event carries.** `world` and `location` come from the event fields first, then from the entity or player. Fallback values must be concrete, never a `BridgeMethod` proxy (see open items).
5. **Event names are the docs names.** `from_location` / `to_location`, `previous_slot` / `new_slot`, `damage_cause`, `final_damage`. No aliases.
6. **Handlers are async-capable.** A handler may be sync or async. Its return value overrides only the fields listed in `docs/src/core/event.md` (`Chat Override`, `Damage Override`, `Respawn Location Override`).

## Open items

- `Event.world` and `Event.location` fall back to `BridgeMethod(self, "world")` / `BridgeMethod(self, "location")` when the event carries neither the field nor an entity. This makes the property return a proxy instead of a value. Replace with a sync fetch once the Java getter name for each event type is confirmed; until then the property returns `None`.
- The event type mapping table in `docs/src/core/event.md` (Event Type Mapping) must be checked against the Java event names.

## Work items

1. Add `Event.cancelled` (done).
2. Replace the `BridgeMethod` fallbacks with confirmed getters or `None`.
3. Verify the event type mapping table against Java.
4. Add doc examples for `cancelled` and tests for the local-state rule.
