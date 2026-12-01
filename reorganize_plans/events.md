# Section: events

Status: Done.

- `Event[T]` is a frozen dataclass with `channel`, `data`, and `raw`.
- `client.events.on_data(handler)`: custom data messages from client mods. Subscribes to `client_mod_data` once.
- `client.events.on_permission_change(handler)`: permission changes. Subscribes to `client_mod_permission` once.
- Status requests use `client.status.on_request`.

Files: `events.py`.
