# Section: scripts-resources

Status: Done.

- `client.scripts.register(name, source, *, auto_start, capabilities, metadata)`: validates the name, source, format (`js`, `javascript`, or `wasm`), and capabilities. Scripts are delivered on join.
- `session.sync_scripts()`: push the current manifest to an online player.
- `client.resources.register(name, data, *, content_type)` / `unregister(name)`: `bytes` are base64-encoded.
- `client.request_data.set(key, value)` / `remove(key)`: values clients read by key.

Files: `registry.py`, `transport.py`.
