
# PyJavaBridge

[![Tests](https://github.com/Omena0/PyJavaBridge/actions/workflows/integration.yml/badge.svg)](https://github.com/Omena0/PyJavaBridge/actions/workflows/integration.yml)

**Expose bukkit APIs to python scripts via easy-to-use wrappers.**

```py
from bridge import *

# Use via /helloworld
@command("Hello world command")
async def helloworld(event: Event):
    event.player.send_message("Hello, World!")
```

The entire API is, at core, asynchronous.
Methods return awaitables, so you may `await` any bridge call to observe when it
completes. Fire-and-forget methods (`send_message`, `teleport`, setters, ...)
complete as soon as the message is queued for the bridge writer; awaiting them
does **not** mean the server has finished applying the change. Use the
`*_sync` accessors when you need a synchronous read.

## Supported versions

- Paper 1.21.11 (compile and integration baseline)
- Minecraft 1.21.11
- Fabric Loader 0.17.3 (client mod)
- Java 21
- Python 3.10+ (`msgpack` and `orjson` are optional; the bridge negotiates JSON
  or MessagePack at handshake time and works without either optional module)

## Documentation

See [The Docs](https://omena0.github.io/PyJavaBridge/)

For quick searches use the pjb cli script.

## Performance

Currently the performance is suboptimal, the current bottleneck is the bridge itself.
You should avoid doing anything that sends many requests over the bridge.
If possible you should always use `server.frame()` to batch requests.

## Changelog

See [changelog.md](changelog.md)

## Integration Testing

PyJavaBridge includes a unified integration test suite that tests the complete
Paper plugin + PJBClient Fabric client mod system together.

### Canonical test command

The unified suite needs explicit Paper and Fabric Loader artifacts:

```bash
./gradlew integrationTest verifyApiCoverage \
  -PpaperJar=/path/to/paper.jar \
  -PfabricLoaderJar=/path/to/fabric-loader.jar
```

`./gradlew integrationTest` without those arguments fails fast with an
actionable message. The suite also requires the independent `client_mod/`
checkout; ordinary plugin builds (`./gradlew build`) do not.

`verifyApiCoverage` fails the build if any registered client capability lacks
passing deny + grant coverage (see `tests/integration/API_COVERAGE.md`).

### Local checks (no Paper/Fabric needed)

```bash
./gradlew build          # plugin + Java unit tests; works without client_mod
PYTHONPATH=src/main/resources/python \
  python3 -m unittest discover -s tests/python_runtime
```

The Python runtime tests exercise the real bridge dispatch, serialization,
configuration, `@preserve`, cooldowns, and menu state with a fake connection.

### What is tested

- Every registered client capability (63/63), denied (permission gate) and granted (execution)
- Permission revocation lifecycle (grant → invoke → revoke → denied)
- Client-server connection and handshake over the `pyjavabridge:client_mod` channel
- All `pjb.*` JavaScript API operations (network, chat, commands, keybinds, audio, draw_2d, draw_3d, raycast, entities, particles, metrics, UI, texture, animate, voice, client preferences, player, inventory, storage, logger, script control, HUD)
- JavaScript and WASM execution through the Javet/V8 sandbox
- Custom data round-trips in both directions
- Permission grant/deny/revoke and isolation
- Protocol robustness (invalid frames, unknown packet types, timeouts, concurrent requests)
- Lifecycle (connect, handshake, disconnect, reconnect, cleanup)

### Test reports

- API coverage inventory: `tests/integration/API_COVERAGE.md`
- Test documentation: `tests/integration/README.md`

## Client Mod (PJBClient)

The PJBClient Fabric mod lives in the `client_mod/` directory (separate git repository at [PJBClient](https://github.com/Omena0/PJBClient)).

Unit tests for the client mod can be run independently:

```bash
./gradlew :client_mod:test
```

## See also

- `tests/integration/README.md` — detailed setup and debugging guide
- `tests/integration/API_COVERAGE.md` — complete API coverage inventory
