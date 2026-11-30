# Integration Test Documentation

This directory contains the unified integration test infrastructure for PyJavaBridge +
PJBClient. The tests exercise the complete system: Paper server + PyJavaBridge plugin +
Fabric client + PJBClient mod, communicating over the real plugin message channel.

## Repository Layout

```tree
tests/integration/
├── API_COVERAGE.md         # Machine-readable API coverage inventory
├── README.md               # This file
├── fixtures/
│   ├── python/
│   │   └── client_mod_probe.py   # Server-side Python probe cases
│   ├── javascript/
│   │   ├── test_core.js          # pjb core API
│   │   ├── test_network.js       # pjb.network.*
│   │   ├── test_chat.js          # pjb.chat.*
│   │   ├── test_commands.js      # pjb.commands.*
│   │   ├── test_keybinds.js      # pjb.keybinds.*
│   │   ├── test_audio.js         # pjb.audio.*
│   │   ├── test_microphone.js    # pjb.microphone.*
│   │   ├── test_draw2d.js        # pjb.draw_2d.*
│   │   ├── test_draw3d.js        # pjb.draw_3d.*
│   │   ├── test_world.js         # raycast, entities, particles, metrics
│   │   ├── test_ui.js            # pjb.ui.*, pjb.menu
│   │   ├── test_misc.js          # texture, animate, voice, client pref
│   │   └── test_player_storage.js # player, inventory, storage, logger
│   └── wasm/
│       ├── answer.wasm           # WASM module returning 42
│       ├── add.wasm              # WASM module adding two i32
│       ├── answer.wat            # WAT source for answer.wasm
│       └── add.wat               # WAT source for add.wasm
├── .github/
│   └── workflows/
│       └── integration.yml       # GitHub Actions CI
```

## How It Works

1. **Build**: The Paper plugin (`shadowJar`) and PJBClient mod (`:client_mod:shadowJar`) are built.
2. **Server**: A temporary Paper server is created in an isolated directory with the freshly built plugin installed.
3. **Client**: A Fabric development client is launched with the freshly built PJBClient mod, auto-connecting to the Paper server via Quick Play.
4. **Handshake**: The client completes the client_mod handshake (HELLO → HELLO_ACK).
5. **Tests**: The Java orchestrator sends `/pjbtest <caseName> <requestId>` commands to the server. Python probe cases on the server use `client_mod.session(player)` to call client APIs and verify results.
6. **Results**: Probe results are written as JSON files which the orchestrator reads and reports.
7. **Cleanup**: All processes are shut down, logs preserved.

## Running Locally

```bash
# From the PyJavaBridge root
./gradlew integrationTest \
  -PpaperJar=/path/to/paper.jar \
  -PfabricLoaderJar=/path/to/fabric-loader.jar
```

### Required artifacts

- **Paper server JAR**: Download from <https://papermc.io/> or use the CI URL (Paper 1.21.4)
- **Fabric Loader JAR**: Download from <https://maven.fabricmc.net/> (version 0.17.3)

### Headless execution

The integration tests support headless Linux execution. Set `-Dpjb.test.headless=true` or use Xvfb:

```bash
Xvfb :99 -screen 0 1024x768x24 &
export DISPLAY=:99
./gradlew integrationTest -PpaperJar=... -PfabricLoaderJar=...
```

## Adding Tests for a New Client API Operation

1. Add a probe case to `fixtures/python/client_mod_probe.py` using the `@probe("case_name")` decorator.
2. Create a JS fixture in `fixtures/javascript/` if the operation needs client-side JavaScript.
3. Create a Java test class in `client_mod/src/integration-test/java/com/pyjavabridge/client/integration/` that calls `runProbeCase("case_name", "request_id")`.
4. Register the test in `IntegrationTestOrchestrator.main()`.
5. Update `API_COVERAGE.md` with the new operation and its test.

## Debugging Failures

- Server logs: `client_mod/build/integration-test/server/logs/`
- Client logs: `client_mod/build/integration-test/client/logs/`
- Test results: `client_mod/build/integration-test/server/plugins/PyJavaBridge/test-results/`
- Probe requests: `client_mod/build/integration-test/server/plugins/PyJavaBridge/test-requests/`

## CI

The GitHub Actions workflow (`.github/workflows/integration.yml`) runs on:

- Pushes to `main`
- Pull requests targeting `main`
- Manual dispatch
- Repository dispatch from PJBClient (when `pjb-client-changed` event is received)

The workflow downloads Paper and Fabric Loader, builds both projects, and runs the full integration suite on Ubuntu with Xvfb.

## Test tiers and cost (measured)

| Tier | Command | Cost | What it covers |
|------|---------|------|----------------|
| Unit (fast) | `./gradlew fastTest` | **~7s wall** (test itself **0.07s**), **0** server/client, ~0 RAM | Connection-independent Python API: `Location`/`Vector`/`WorldTime`, enums, `BridgeError` hierarchy, `Config`, `State`, `Cooldown`, `TextComponent`, `ItemBuilder`, `BookBuilder` |
| Integration (full) | `./gradlew integrationTest verifyApiCoverage` | ~130s test + one Paper start + one Fabric launch | 39 tests incl. 63-capability matrix (99s), 8 revocations, in-server Python API self-test (51 behaviour-verified checks), plus lifecycle/protocol/script tests |
| Rendering | (not yet implemented) | — | pixel/framebuffer verification — documented gap |

The unit tier starts **no server and no client**; it imports the bridge package with
`PYTHONPATH=src/main/resources/python` and exercises pure-Python behaviour.

### Reuse strategy (avoid per-test client launches)
- All integration tests share **one** Paper server and **one** Fabric client per run.
- Server-side Python API tests run **inside** the live server (`api_selftest.py`)
  via the test-mode request poller — no extra client launch.
- `tests/integration/lib/{server,bot}.mjs` provide a Mineflayer harness (node +
  `mineflayer` installed) for tests that need only a connected player; use it
  instead of launching Minecraft when the Fabric client is not required.
