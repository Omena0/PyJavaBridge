# Section: input

Status: Deferred.

- Java capabilities exist for mouse and key events (`events.mouse.button`, `events.mouse.move`, `events.keydown`, `events.keyup`) and event subscriptions (`event.subscriptions.on`/`off`).
- Needed: a server-side typed subscription API that forwards client input events as `Event[T]` values.
- Blocked on: deciding the subscription model (per player vs global) and the event payload schemas.
