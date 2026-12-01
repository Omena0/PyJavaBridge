# Section: keybinds

Status: Deferred.

- Java capabilities exist: `keybinds.register`, `keybinds.unregister`, and the `events.keybind`/`events.keydown`/`events.keyup` event streams.
- Needed: a typed `Keybind` handle with a handler callback, and typed key names.
- Blocked on: confirming argument and result schemas and how key events are delivered to the server.
