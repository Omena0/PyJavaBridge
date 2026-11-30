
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
Though you do not need to await any methods unless you want to wait for the call to complete.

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

```bash
./gradlew integrationTest
```

This builds both the Paper plugin and PJBClient mod, starts a temporary Paper
server and Fabric client, and runs the full cross-component integration suite.

Requires a Paper server JAR and Fabric Loader JAR:

```bash
./gradlew integrationTest verifyApiCoverage \
  -PpaperJar=/path/to/paper.jar \
  -PfabricLoaderJar=/path/to/fabric-loader.jar
```

`verifyApiCoverage` fails the build if any registered client capability lacks
passing deny + grant coverage (see `tests/integration/API_COVERAGE.md`).

Fast feedback (no server/client, ~0.1s test): `./gradlew fastTest`.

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
