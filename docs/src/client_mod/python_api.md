# Client Mod Python API

The server-side Python extension is `bridge.extensions.client_mod`. It is the only
import most scripts need:

```python
from bridge.extensions.client_mod import client
```

The API has two levels:

- **`client`** is the server-wide entry point. It handles server-list status, client
  scripts, downloadable resources, request data, and events.
- **`client.session(player)`** is a per-player handle. It exposes feature namespaces:
  `permissions`, `audio`, `world`, `ui`, and `prefs`.

## Conventions

- **Async calls** return a `ClientTask`. Await it for the typed result. If you don't
  await it, the request still runs.
- **Timeouts** are seconds as `float`, passed as `timeout=`. The default is
  `client.defaults.timeout` (1.0 s). Prompts default to `client.defaults.prompt_timeout` (60 s).
- **Errors** raise. Every error derives from `ClientModError`, which derives from
  `BridgeError`. Use `session.try_call(...)` when you want `Ok`/`Err` values instead.
- **Typing**: the whole public API is annotated and passes pyright in strict mode.
  Values from the client are `JsonObject` (a read-only JSON mapping) unless a typed
  result exists.

### Errors

| Error | When |
|---|---|
| `ClientModError` | Base class for everything below |
| `SessionUnavailableError` | The player has no bound client-mod session |
| `ClientTimeoutError` | The client did not answer within `timeout` |
| `InvalidArgumentError` | An argument is wrong. Also a `ValueError`. The message names the argument |
| `CapabilityError` | The client reported a failure. Has `capability`, `code`, `message`, `detail` |
| `PermissionDeniedError` | The capability needs a permission the player has not granted. A `CapabilityError` |

```python
from bridge.extensions.client_mod import client, PermissionDeniedError

try:
    hit = await client.session(player).world.raycast(max_distance=32)
except PermissionDeniedError:
    await player.send_message("Grant raycast permission first.")
```

## Debugging

```python
from bridge.extensions.client_mod import client
client.defaults.debug = True
```

With debug on, every request logs one line on the `bridge.client_mod` logger with a
request id, the capability, and the latency. Failures log with the same id.

`client.describe()` returns the current timeouts, debug switch, and subscribed events.

## Per-player session

```python
from bridge.extensions.client_mod import client
session = client.session(player)
await session.is_available()   # bool
await session.call("raycast.cast", {"max_distance": 8.0}, timeout=2.0)  # escape hatch
await session.try_call("raycast.cast")                                     # Ok | Err
await session.send_data("ping", {"n": 1})
await session.sync_scripts()   # push client scripts registered after the player joined
```

`session.call` is the escape hatch for capabilities without a typed method. Capability
names are checked before anything is sent.

## Permissions

```python
from bridge.extensions.client_mod import client
session = client.session(player)
granted = await session.permissions.current()        # list[str]
ok = await session.permissions.is_granted("chat.send.client")
await session.permissions.request(
    ["chat.send.client"],
    reason="Post your chat through the client",
    remember=True,
    timeout=60.0,
)
```

`request` opens the consent prompt on the client. Scripts that call `script.control.*`
capabilities are prompted automatically the first time.

## Audio

```python
from bridge.extensions.client_mod import client
session = client.session(player)
stream_id = await session.audio.play_file("intro.wav")
stream_id = await session.audio.play_generator(pcm_chunks)   # Iterable or AsyncIterable of bytes
await session.audio.pause(stream_id)
await session.audio.resume(stream_id)
await session.audio.set_volume(stream_id, 0.5)
await session.audio.stop(stream_id)
```

`play_file` decodes with `ffmpeg`, except WAV is also passed through ffmpeg. It raises
`CapabilityError` with code `NO_FFMPEG` when ffmpeg is not installed on the server. Both
play methods return the stream id after the source ends. Pass `stop_when_done=False` to keep the
stream open.

Sync iterables are read on a worker thread, so a slow generator does not block the event loop.

## World

```python
from bridge.extensions.client_mod import client
session = client.session(player)
hit = await session.world.raycast(max_distance=64.0, include_fluids=False)
hit["hit"]                                  # bool
entities = await session.world.entities()
nearby = await session.world.query_entities({"type": "player"})
await session.world.particles("minecraft:flame", at=(0.0, 64.0, 0.0), count=10, spread=0.5)
stats = await session.world.metrics()
```

## UI

```python
from bridge.extensions.client_mod import client
session = client.session(player)
answer = await session.ui.confirm("Join the event?", "Teleport to the arena?", remember_option=True)
if answer.accepted:
    ...
answer.remember    # the player ticked "don't ask again"
answer.timed_out   # the prompt expired
```

## Microphone

```python
from bridge.extensions.client_mod import client

session = client.session(player)
stream_id = await session.microphone.start(sample_rate=16000, channels=1)
await session.microphone.set_mute(True)
await session.microphone.subscribe_levels(stream_id, interval=0.25)
await session.microphone.configure_vad(True, threshold=0.02, min_speech=0.2)
state = await session.microphone.state()   # MicrophoneState
await session.microphone.unsubscribe_levels(stream_id)
await session.microphone.stop(stream_id)
```

Level reports and voice-activity events arrive as data messages on the
`microphone.level` and `microphone_vad` channels; register a handler with `client.events.on_data`.

## Voice

A player hears another player's microphone with `session.voice.listen`. The speaker's client
sends mic chunks to the server, which relays them to every listener. Each listener's client plays
them on the stream `voice:<speaker>`.

```python
from bridge.extensions.client_mod import client

listener = client.session(player)
await listener.voice.listen("Alice", sample_rate=16000, channels=1)
await listener.voice.stop_listening("Alice")
```

The sample rate and channel count must match the speaker's `microphone.start`.

## Preferences

Preferences are key/value pairs stored on the player's client. Values must be JSON.

```python
from bridge.extensions.client_mod import client
session = client.session(player)
await session.prefs.set("hud.scale", 1.5)
scale = await session.prefs.get("hud.scale")   # None when unset
await session.prefs.set("hud.scale", None)     # removes the key
```

## Server-list status

Use `client.status` to answer server-list pings. Return a `StatusResponse` from the
handler to replace the default entry for that ping. Return `None` to keep the default.

```python
from bridge.extensions.client_mod import client
from bridge.extensions.client_mod import (
    RichGradient, RichLine, RichMotdText, RichSpan, StatusResponse, Event, client,
)

client.status.register_permissions(["chat.send.client"])
client.scripts.register("hud.js", open("hud.js").read(), capabilities=["logger.info"])

@client.status.on_request
def answer_ping(event: Event[dict[str, object]]) -> StatusResponse:
    return StatusResponse(
        motd=RichMotdText(
            lines=[
                RichLine(spans=[RichSpan("Welcome", color="gold", bold=True)]),
                RichLine(text="Rich text", gradient=RichGradient("#55ffff", "#ff55ff")),
            ],
            background=BANNER_PNG_B64,      # at most 2048x512
        ),
        favicon=ICON_PNG_B64,               # at most 512x512
        server_name="My Server",
        online_players=len(server.players),
        max_players=20,
        features=["proto-v2"],
    )
```

Limits:

- The MOTD has at most `MAX_MOTD_LINES` (2) lines. More raises `ValueError`.
- Gradients run horizontally across each line or span. Colours are `#rrggbb`, a named colour, or an RGB int.
- The banner is a base64 PNG, at most 2048x512 and 4 MB, drawn behind the whole entry.
- The icon is a base64 PNG, at most 512x512. The client draws it at 32x32.

`client.status.on_request` receives an `Event` whose `data` has `remote` (the pinging
address) and `client` (the client's reported info).

### Advertised scripts and permissions

```python
from bridge.extensions.client_mod import client
client.status.register_script("hud.js", source, capabilities=["logger.info"])
client.status.unregister_script("hud.js")
client.status.register_permissions(["chat.send.client"])
client.status.unregister_permissions(["chat.send.client"])
```

These are listed in the ping so clients can see what the server will ask for before joining.

## Scripts and resources

```python
from bridge.extensions.client_mod import client
client.scripts.register(
    "hud.js",
    source,
    auto_start=True,
    capabilities=["logger.info"],
    metadata={"format": "js"},     # "js" (default) or "wasm"
)
client.resources.register("config.json", b'{"theme":"dark"}', content_type="application/json")
client.resources.unregister("config.json")
```

Scripts registered here are delivered to every client on join. The server sends a hash
manifest, and the client downloads source only when its cached copy is missing or changed.

## Request data

Values a client can read by key through its request-data channel:

```python
from bridge.extensions.client_mod import client
await client.request_data.set("server_name", "My Server")
await client.request_data.remove("server_name")
```

## Events

```python
from bridge.extensions.client_mod import client, Event

@client.events.on_data
def from_client(event: Event[dict[str, object]]) -> None:
    print(event.channel, event.data)

@client.events.on_permission_change
def permissions_changed(event: Event[dict[str, object]]) -> None:
    ...
```

Handlers are plain functions, sync or async-friendly. They receive an `Event` with
`channel`, `data`, and `raw`.

## Types

| Name | Purpose |
|---|---|
| `ClientTask[T]` | Awaitable request handle. `await` gives `T` |
| `Result[T]` = `Ok[T] \| Err` | Returned by `try_call` |
| `JsonValue`, `JsonObject` | The JSON types used by raw payloads |
| `Event[T]` | Notification payload with `channel`, `data`, `raw` |
| `ConfirmResult` | Answer from `ui.confirm` |
| `RichMotdText`, `RichLine`, `RichSpan`, `RichGradient`, `StatusResponse` | Server-list status |
| `ClientInfo` | Returned by `client.describe()` |
| `Defaults` | Type of `client.defaults` |
