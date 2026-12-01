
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
- Python 3.12+ (`msgpack` and `orjson` are optional; the bridge negotiates JSON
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

## Client Mod (PJBClient)

The PJBClient Fabric mod lives in the `client_mod/` directory (separate git repository at [PJBClient](https://github.com/Omena0/PJBClient)).

Unit tests for the client mod can be run independently:

```bash
./gradlew :client_mod:test
```

## Local build deployment

For the `omena0` local user only:

- `./gradlew build` replaces the plugin JAR in `server/plugins`.
- A `client_mod` build replaces the client JAR in `~/QuickMC/.minecraft/mods`
  when that instance directory exists.

Other users are skipped; client deployment leaves the instance untouched when
`~/QuickMC/.minecraft` is absent.

## See also

- `tests/integration/README.md` — detailed setup and debugging guide
- `tests/integration/API_COVERAGE.md` — complete API coverage inventory
