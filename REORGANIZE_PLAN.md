# Client Mod Python API: Reorganize Plan

Branch: `reorganize`. Scope: the Python user API `bridge.client_mod`.
The Fabric Java mod and its wire protocol are unchanged.

Full design: this file. Per-section plans: `reorganize_plans/<section>.md`.

## Decisions

| Question | Decision |
|---|---|
| Python minimum | 3.12 (`pyrightconfig.json` `pythonVersion`, README updated) |
| Package | `bridge.client_mod` (package, `py.typed`) |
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


## Scope expansion: entire public API

The reorganization is no longer limited to the client mod. It covers the whole public
Python API, organized by the docs sidebar categories. Measured on this branch:

- 147 public classes, 913 public methods in `wrappers.py`, `api.py`, `helpers.py`, `decorators.py`, and `extensions/*.py` (27 extension modules)
- 90 documentation pages
- Breaking changes allowed everywhere; no compatibility shims

The client mod (`client_mod`) is one section of this plan and is considered done for the
purposes of the core work, except for the deferred domains listed below.

### Whole-API sections (one plan file each under `reorganize_plans/`)

| Section | Docs category | Scope |
|---|---|---|
| core-server | Core | `server`, `event`, `entity`, `player` |
| world | World & Space | `world`, `location`, `block`, `chunk`, `vector` |
| items | Items & Inventory | `item`, `itembuilder`, `inventory`, `recipe` |
| effects | Effects & Attributes | effects, potions, attributes, advancements, fireworks, text, books |
| ui | Scoreboards & UI | menus, sidebar, action/boss bars, scoreboard, teams |
| helpers | Helpers | config, state, cooldown, paginator, enums |
| display | Display Entities | holograms, block/item displays |
| extensions | Extensions | the 27 extension modules (npc, quest, dialog, shop, ...) |
| utilities | Utilities | raycast, chat, reflect |
| internals | Internals | bridge, event internals, execution, serialization, lifecycle, debugging |
| client-mod | Client Mod | Done (see above); deferred domains below |

Each section plan must cover: public names, typing (generics/TypeVar/ParamSpec), async vs
sync rule, error model, docs page rewrite, executable examples, and tests.

### Deferred client-mod domains (carried over)

draw, textures, menus, keybinds, input. Blocked on confirming Java argument/result schemas.

### Phases

1. Inventory: list every public name per section and mark keep / rename / remove. (read-only)
2. Core server, events, entities, players (highest use; most dependent sections).
3. World, items, effects, UI, helpers (value types and their dependencies).
4. Display and extensions (largest surface; one module per extension).
5. Utilities and internals (last; depend on everything else).
6. Docs rebuild per section and executable example tests for the whole API.

### Decisions (answered)

- **Sync vs async:** decided per call. A call is async when it crosses to the client or waits on IPC; local state stays sync.
- **Extension layout:** a module (package) when an extension is large; small extensions stay a single file.
- **Layering:** helpers are part of the core module and may use internals. Extensions may only use the public API. Enforced in review and by a test (planned).
- **client_mod placement:** moved from `bridge/extensions/client_mod` to `bridge/client_mod` (core), because it is core functionality, not an extension. Done in the first whole-API step.

### Progress

- Step 0 (done): `client_mod` moved into core as `bridge/client_mod`. Old `bridge.extensions` re-exports removed. 62 Python tests pass.
- Step 1 (done): `reorganize_plans/inventory.md` generated from source: 180 classes, 978 methods (56 async), 51 modules.
- Step 2 (done): `reorganize_plans/core-server.md` records keep / rename / remove decisions for `Server`, `Event`, `Entity`, `Player`.
- Step 3 (next): apply the core-server decisions (remove the listed `set_*` methods, replace them with property setters, update callers and docs).
