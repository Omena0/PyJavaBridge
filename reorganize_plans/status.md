# Section: status

Status: Done.

- `client.status.on_request(handler)`: `handler` gets an `Event` with `remote` and `client` in `data`. Returning a `StatusResponse` replaces the ping response for that request. Returning `None` keeps the default.
- `client.status.register_script` / `unregister_script`: advertise scripts in the ping.
- `client.status.register_permissions` / `unregister_permissions`: advertise permissions in the ping.
- `StatusResponse` and the rich MOTD types (`RichMotdText`, `RichLine`, `RichSpan`, `RichGradient`) are in `motd.py`. Limits: 2 MOTD lines, banner up to 2048x512, icon up to 512x512.

Files: `motd.py`, `registry.py`, `events.py`.
