---
title: Client Mod (Python)
subtitle: Server-side Python API for interacting with client mods
---

# Client Mod (Python)

The server-side Python extension `bridge.client_mod` lets scripts interact with the PJBClient Fabric mod installed on players' clients. It is the only import most scripts need:

```python
from bridge.client_mod import client
```

The API has two levels:

- **`client`** is the server-wide entry point. It handles server-list status, client scripts, downloadable resources, request data, and events.
- **`client.session(player)`** is a per-player handle. It exposes feature namespaces: `permissions`, `audio`, `world`, `ui`, `prefs`, `microphone`, and `voice`.

See [Client Overview](../../client/index) for what the client side can do and what capabilities each feature requires.

---

## Conventions

- **Async calls** return a `ClientTask`. Await it for the typed result. If you don't await it, the request still runs fire-and-forget.
- **Timeouts** are seconds as `float`, passed as `timeout=`. The default is `client.defaults.timeout` (1.0 s). Prompts default to `client.defaults.prompt_timeout` (60 s).
- **Errors** raise. Every error derives from `ClientModError`, which derives from `BridgeError`. Use `session.try_call(...)` when you want `Ok`/`Err` values instead.
- **Typing**: the whole public API is annotated and passes pyright in strict mode. Values from the client are `JsonObject` (a read-only JSON mapping) unless a typed result exists.

---

## Entry point

```python
from bridge.client_mod import client

session = client.session(player)
hit = await session.world.raycast(max_distance=32)
await session.audio.play_file("intro.wav")
```

### `client` attributes

| Attribute | Type | Purpose |
|---|---|---|
| `defaults` | `Defaults` | Process-wide timeouts and debug switch |
| `status` | `StatusRegistry` | Server-list status registration |
| `scripts` | `ScriptRegistry` | Client scripts delivered on join |
| `resources` | `ResourceRegistry` | Files clients can fetch |
| `request_data` | `RequestDataRegistry` | Values clients can read through the request-data channel |
| `events` | `EventHub` | Decorator-style handlers for client data and permission changes |

### `client.session(player)`

Return the client-mod handle for a player. The handle is cheap to create; create one per call site or keep it for the player's session.

```python
session = client.session(player)
if await session.is_available():
    await session.sync_scripts()
```

### `client.describe()`

Return a snapshot of current settings and subscriptions as `ClientInfo`.

---

## Per-player session

Create one with `client.session(player)`. Feature areas hang off the session as namespaces:

| Namespace | Type | Purpose |
|---|---|---|
| `permissions` | `Permissions` | Request and query granted capabilities |
| `audio` | `Audio` | Stream audio to the client |
| `world` | `World` | Client-side world queries and particle effects |
| `ui` | `Ui` | Confirmation prompts |
| `prefs` | `Prefs` | Key/value preferences stored on the client |
| `microphone` | `Microphone` | Microphone capture, mute, levels, VAD |
| `voice` | `Voice` | Voice chat listen/stop |

### `session.player`

The `Player` this handle is bound to.

### `session.is_available()`

Whether the player has a bound client-mod session right now. Use this to decide whether to offer client features at all. Requests made while unavailable raise `SessionUnavailableError`.

### `session.call(capability, args, *, handle=None, timeout=None)`

Invoke any registered client capability by name. This is the escape hatch for capabilities without a typed method. Failures raise.

```python
result = await session.call("raycast.cast", {"max_distance": 32.0}, timeout=2.0)
```

### `session.try_call(capability, args, *, handle=None, timeout=None)`

Like `call`, but returns `Ok`/`Err` instead of raising.

### `session.send_data(channel, payload, *, timeout=None)`

Send a custom data message to the player's client mod. Client mods answer on the same channel; listen with `client.events.on_data`.

### `session.sync_scripts()`

Send the current client script manifest to this player. Scripts registered with `client.scripts.register` are sent on join automatically; call this after registering a script while the player is online.

---

## Permissions

Access it as `session.permissions`. Permissions are grants made BY the player TO the server, managed per player/session through the server request/prompt flow; they are never global.

```python
granted = await session.permissions.current()        # list[str]
ok = await session.permissions.is_granted("chat.send.client")
await session.permissions.request(
    ["chat.send.client"],
    reason="Post your chat through the client",
    remember=True,
    timeout=60.0,
)
```

| Method | Purpose |
|---|---|
| `current()` | Capabilities the player has granted to this session |
| `is_granted(capability)` | Whether a capability is currently granted |
| `request(capabilities, *, reason, remember, timeout)` | Ask the player to grant capabilities |

`request` opens the full-screen consent UI on the client. The player decides whether to grant each capability. Accepted grants persist across sessions when `remember=True`. The server must only request capabilities it actually needs.

---

## Audio

Access it as `session.audio`. Streams are identified by a `stream_id`. Pass the id returned by `play_file` or `play_generator` to `pause`, `resume`, `set_volume`, or `stop`.

```python
stream_id = await session.audio.play_file("intro.wav")
stream_id = await session.audio.play_generator(pcm_chunks)   # Iterable or AsyncIterable of bytes
await session.audio.pause(stream_id)
await session.audio.resume(stream_id)
await session.audio.set_volume(stream_id, 0.5)
await session.audio.stop(stream_id)
```

`play_file` decodes with `ffmpeg`, except WAV is also passed through ffmpeg. It raises `CapabilityError` with code `NO_FFMPEG` when ffmpeg is not installed on the server. Sync iterables are read on a worker thread, so a slow generator does not block the event loop.

| Method | Arguments | Purpose |
|---|---|---|
| `play_file(path, *, stream_id, sample_rate, channels, chunk_size, stop_when_done)` | path: audio file path | Decode and stream until end |
| `play_generator(source, *, stream_id, sample_rate, channels, chunk_size, stop_when_done)` | source: iterable/async iterable/callable of bytes | Stream PCM bytes |
| `stop(stream_id)` | stream_id | Stop a stream |
| `pause(stream_id)` | stream_id | Pause a stream |
| `resume(stream_id)` | stream_id | Resume a paused stream |
| `set_volume(stream_id, volume)` | stream_id, volume (1.0 = original) | Set stream volume |

---

## World

Access it as `session.world`. Client-side world queries and particle effects as seen by the player's client.

```python
hit = await session.world.raycast(max_distance=64.0, include_fluids=False)
entities = await session.world.entities()
nearby = await session.world.query_entities({"type": "player"})
await session.world.particles("minecraft:flame", at=(0.0, 64.0, 0.0), count=10, spread=0.5)
stats = await session.world.metrics()
```

| Method | Arguments | Purpose |
|---|---|---|
| `raycast(*, max_distance, include_fluids, timeout)` | max_distance: float, include_fluids: bool | Cast a ray from the player's eyes |
| `entities(*, query, timeout)` | query: mapping | List client-side entities matching query |
| `query_entities(*, query, timeout)` | query: mapping | Query entities with richer filter |
| `particles(*, particle, at, velocity, count, spread, timeout)` | particle: str, at: tuple | Spawn particles on the client |
| `metrics(*, timeout)` | — | Client performance metrics |

---

## UI

Access it as `session.ui`. Player-facing confirmation prompts.

```python
answer = await session.ui.confirm("Join the event?", "Teleport to the arena?", remember_option=True)
if answer.accepted:
    ...
```

| Method | Arguments | Purpose |
|---|---|---|
| `confirm(*, title, message, remember_option, timeout)` | title: str, message: str | Show a yes/no prompt |

`ConfirmResult` has fields `accepted`, `remember`, and `timed_out`.

---

## Preferences

Access it as `session.prefs`. Preferences are key/value pairs stored on the player's client. Values must be JSON-compatible.

```python
await session.prefs.set("hud.scale", 1.5)
scale = await session.prefs.get("hud.scale")   # None when unset
await session.prefs.set("hud.scale", None)     # removes the key
```

| Method | Arguments | Purpose |
|---|---|---|
| `get(key, *, timeout)` | key: str | Return stored value, or None |
| `set(key, value, *, timeout)` | key: str, value: JSON | Store value (None removes key) |

---

## Microphone

Access it as `session.microphone`. Captured audio is sent to the server on the `microphone_control` and `microphone` channels. Levels and voice-activity events arrive through `client.events.on_data` on the `microphone.level` and `microphone_vad` channels.

```python
stream_id = await session.microphone.start(sample_rate=16000, channels=1)
await session.microphone.set_mute(True)
await session.microphone.subscribe_levels(stream_id, interval=0.25)
await session.microphone.configure_vad(True, threshold=0.02, min_speech=0.2)
state = await session.microphone.state()
await session.microphone.unsubscribe_levels(stream_id)
await session.microphone.stop(stream_id)
```

| Method | Arguments | Purpose |
|---|---|---|
| `start(*, stream_id, sample_rate, channels, chunk_size, timeout)` | — | Open microphone and start capturing |
| `stop(stream_id, *, timeout)` | stream_id | Stop capture |
| `set_mute(muted, *, timeout)` | muted: bool | Mute/unmute |
| `state(*, timeout)` | — | Return `MicrophoneState` |
| `subscribe_levels(stream_id, *, interval, timeout)` | stream_id, interval: float | Receive level reports |
| `unsubscribe_levels(stream_id, *, timeout)` | stream_id | Stop level reports |
| `configure_vad(enabled, *, threshold, min_speech, timeout)` | enabled: bool | Configure voice-activity detection |

---

## Voice

Access it as `session.voice`. A player hears another player's microphone with `session.voice.listen`. The speaker's client sends mic chunks to the server, which relays them to every listener. Each listener's client plays them on the stream `voice:<speaker>`.

```python
listener = client.session(player)
await listener.voice.listen("Alice", sample_rate=16000, channels=1)
await listener.voice.stop_listening("Alice")
```

The sample rate and channel count must match the speaker's `microphone.start`.

| Method | Arguments | Purpose |
|---|---|---|
| `listen(source_player, *, stream_id, sample_rate, channels, timeout)` | source_player: str | Start listening to a speaker |
| `stop_listening(source_player, *, stream_id, timeout)` | source_player: str | Stop listening |

---

## Server-list status

Use `client.status` to answer server-list pings. Return a `StatusResponse` from the handler to replace the default entry for that ping. Return `None` to keep the default.

```python
from bridge.client_mod import client, RichMotdText, RichLine, RichSpan, StatusResponse

@client.status.on_request
def answer_ping(event):
    return StatusResponse(
        motd=RichMotdText(
            lines=[
                RichLine(spans=[RichSpan("Welcome", color="gold", bold=True)]),
                RichLine(text="Rich text"),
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

| Limit | Value |
|---|---|
| MOTD lines | At most `MAX_MOTD_LINES` (2) |
| Banner | Base64 PNG, at most 2048×512 and 4 MB |
| Icon | Base64 PNG, at most 512×512 |

`client.status.on_request` receives an `Event` whose `data` has `remote` (the pinging address) and `client` (the client's reported info).

### Advertised scripts and permissions

```python
client.status.register_script("hud.js", source, capabilities=["logger.info"])
client.status.unregister_script("hud.js")
client.status.register_permissions(["chat.send.client"])
client.status.unregister_permissions(["chat.send.client"])
```

These are listed in the ping so clients can see what the server will ask for before joining.

---

## Scripts and resources

```python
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

Scripts registered here are delivered to every client on join. The server sends a hash manifest, and the client downloads source only when its cached copy is missing or changed.

---

## Request data

Values a client can read by key through its request-data channel:

```python
client.request_data.set("server_name", "My Server")
client.request_data.remove("server_name")
```

---

## Events

```python
from bridge.client_mod import client, Event

@client.events.on_data
def from_client(event: Event[dict[str, object]]) -> None:
    print(event.channel, event.data)

@client.events.on_permission_change
def permissions_changed(event: Event[dict[str, object]]) -> None:
    ...
```

Handlers are plain functions, sync or async-friendly. They receive an `Event` with `channel`, `data`, and `raw`.

---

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

---

## Errors

| Error | When |
|---|---|
| `ClientModError` | Base class for everything below |
| `SessionUnavailableError` | The player has no bound client-mod session |
| `ClientTimeoutError` | The client did not answer within `timeout` |
| `InvalidArgumentError` | An argument is wrong. Also a `ValueError`. |
| `CapabilityError` | The client reported a failure. Has `capability`, `code`, `message`, `detail` |
| `PermissionDeniedError` | The player has not granted the capability. A `CapabilityError` |

```python
from bridge.client_mod import client, PermissionDeniedError

try:
    hit = await client.session(player).world.raycast(max_distance=32)
except PermissionDeniedError:
    player.send_message("Grant raycast permission first.")
```

### Debugging

```python
client.defaults.debug = True
```

With debug on, every request logs one line on the `bridge.client_mod` logger with a request id, the capability, and the latency. Failures log with the same id.
