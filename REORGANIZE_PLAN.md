# Client Mod Python API: Reorganize Plan

Branch: `reorganize`. Scope: the Python user API `bridge.extensions.client_mod`.
The Fabric Java mod and its wire protocol are unchanged.

Full design: this file. Per-section plans: `reorganize_plans/<section>.md`.

## Decisions

| Question | Decision |
|---|---|
| Python minimum | 3.12 (`pyrightconfig.json` `pythonVersion`, README updated) |
| Package | `bridge.extensions.client_mod` (package, `py.typed`) |
| Entry point | `client` (manager) and `client.session(player)` (per player). No aliases |
| Feature namespaces | `session.permissions`, `session.audio`, `session.world`, `session.ui`, `session.prefs`. Server-wide: `client.status`, `client.scripts`, `client.resources`, `client.request_data`, `client.events` |
| Errors | Raise by default under `ClientModError` (a `BridgeError`). `session.try_call` returns `Ok`/`Err` |
| Timeouts | Seconds as `float` (`timeout=`). Defaults in `client.defaults` |
| Roadmap domains | Only where a Java capability exists. Draw, keybinds, input: deferred. Voice: excluded |
| Typing | Strict pyright on the package (`pyrightconfig.json` `strict`). Hand-written `.pyi` stubs for client_mod removed |
| Compatibility | None. Old names removed. Docs and local test scripts ported |

## Status

| Section | Status | Notes |
|---|---|---|
| core | Done | `client`, `ClientMod`, `ClientSession`, `describe()`, debug logging |
| errors | Done | Hierarchy; `try_call` |
| typing | Done for the package | Strict pyright: 0 errors. `py.typed` present |
| specs | Partial | Capability names validated; declarative `CapabilitySpec` codec not built |
| status | Done | `client.status.on_request` replaces ping responses |
| permissions | Done | `request`, `current`, `is_granted` |
| scripts-resources | Done | `client.scripts`, `client.resources`, `client.request_data` |
| events | Done | `Event[T]`, `client.events.on_data`, `on_permission_change` |
| world | Done | raycast, entities, query, particles, metrics |
| audio | Done | play_file, play_generator, pause/resume/set_volume/stop. No stream handle object yet |
| ui | Done | `confirm` returns `ConfirmResult` |
| prefs | Done | get/set |
| draw | Deferred | Java has `draw.2d.*`/`draw.3d.*`; typed helpers not written |
| textures | Deferred | Java has `texture.*`; no typed API |
| menus | Deferred | Sandbox-side menu API; no typed client API |
| keybinds | Deferred | Java has `keybinds.*`; no typed API |
| input | Deferred | Event forwarding needs Java-side design |
| microphone | Done | Java: `microphone.*` now drives `MicManager` (capture, mute, levels, VAD). Python: `session.microphone` |
| voice | Done | Server relays `microphone_chunk` to listeners as `audio_stream_chunk`; `session.voice.listen(speaker)`. Real capture/playback not verified (no input device) |
| docs-examples | Done | `python_api.md` rewritten. Every python example runs in `tests/python_runtime/test_client_mod_docs_examples.py` |
| tests-tooling | Done | 56 Python tests pass (fake connection, doc examples). Integration suite 39/39 |
| packaging | Done | `MANIFEST`, `pyrightconfig.json`, stubs removed. `copyBridgePython` copies the package |

## Resolved blocker

The integration failure at client startup was a laptop sleep: the display was off, so no window could be created. With the display awake the suite passes 39/39.

## Fixed during verification

- Doc examples were fragments that relied on earlier blocks. They are now self-contained.
- Event subscriptions were tracked globally, so a second connection (for example after a reload) never resubscribed. They are now tracked per connection.

## Next steps

1. Typed result schemas for `world` and `prefs` against the Java responses (`JsonObject` today).
2. The `CapabilitySpec` codec (`specs.md`).
3. Deferred domains (draw, textures, menus, keybinds, input) once their Java schemas are confirmed.
