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
| voice | Excluded | Mic/VAD/voice are stubbed in Java |
| docs-examples | Partial | `python_api.md` rewritten. Executable doc-example test not written |
| tests-tooling | Partial | 52 Python tests pass (fake connection). Integration probe ported. Integration suite blocked (see below) |
| packaging | Done | `MANIFEST`, `pyrightconfig.json`, stubs removed. `copyBridgePython` copies the package |

## Open blocker

The integration suite (`gradle integrationTest`) fails at the client-join stage in
this environment. The Minecraft client starts, logs `PJB client mod initialized`,
then produces no further output and never reaches the title screen. This happened on
two consecutive runs. The Paper side starts normally. No crash report and no
`hs_err` file were written. Root cause not yet identified; the Python changes do not
run before this point.

## Next steps

1. Diagnose the client startup hang (thread dump at the stall point, display/GPU environment).
2. Write the executable doc-example test (every `python` block in `docs/src/client_mod/` runs against a fake connection).
3. Implement the deferred domains in the order of their section plans once their Java capabilities are confirmed.
