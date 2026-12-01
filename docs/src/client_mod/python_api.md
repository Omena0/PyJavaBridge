---
title: Client Mod Server API
subtitle: Python session API for client capabilities
---

# Client Mod Server API

The server-side extension is `bridge.extensions.client_mod`. It exposes a
per-player session. All methods are awaitable; most support an explicit timeout.

```python
from bridge import server
from bridge.extensions.client_mod import client as client_mod

player = await server.get_player("Alice")
session = client_mod.session(player)
```

`session`, `for_player`, and `player` are equivalent entry points.

## Availability and identity

```python
if not await session.is_available():
    return
```

`is_available()` returns true when the player's client-mod TCP session is bound.
It is a direct check and does not poll.

## Capability calls

### `session.command(capability, args=None, handle=None, timeout_ms=1000)`

Invoke any client capability by name. Returns a dictionary containing `status`
and either `result` or an error code/message.

```python
result = await session.command("draw.2d.text", {
    "text": "Hello",
    "pos": [0.5, 0.1],
    "font_size": 24,
})

handle = result["result"]["handle"]
```

Use the capability-specific helpers when they exist; use `command` for drawing
primitives, menus, textures, and other raw operations. Capability names are
validated before a request is sent; unknown names, invalid permission lists,
non-dict arguments, and non-positive timeouts raise `ValueError` locally.

### `session.data(channel, payload=None, timeout_ms=1000)`

Send a custom data payload to the client. The client can receive it only when
`events.network.custom_recv` is subscribed/granted. The result is the client
acknowledgement/response.

```python
await session.data("my_channel", {"action": "refresh"})
```

### Result and errors

`command`/`data` return a dict shaped like:

```python
{"status": "ok", "result": {...}}
# or
{"status": "fail", "code": "PERMISSION_DENIED", "message": "..."}
```

Do not treat exceptions or a missing client as success. Check `status` when the
operation's outcome matters.

## Permissions

```python
await session.set_permissions(
    ["draw.2d.text", "draw.2d.update"],
    reason="Show the HUD",
    remember_prompt=True,
    timeout_ms=60_000,
)
granted = await session.get_permissions()
```

`set_permissions` requests the exact list shown to the player; `get_permissions`
returns the currently granted list. The custom consent screen may time out; in
test mode the client auto-accepts, but production always prompts unless the grant
was persisted with Remember.

Scripts additionally declare required capabilities in metadata. See
[Capabilities](capabilities.md).

## Script registration

Register scripts once from server initialization. This automatically advertises
the script in the status response and adds its capabilities to the join
permission request. The server owns the registry and synchronizes manifests to
the client on every join:

```python
await client_mod.register_script(
    "hud",
    source,
    auto_start=True,
    metadata={
        "format": "js",
        "capabilities": ["draw.2d.text", "draw.2d.update"],
    },
)
```

The client caches script source and metadata by hash; matching hashes do not send
source again. `session.register_script(...)` is retained as a compatibility helper
and delegates to the same server registry. Force a sync with
`client_mod.sync_scripts(player)`.

For WASM:

```python
await session.register_script(
    "wasm-tool",
    base64_wasm_source,
    auto_start=True,
    metadata={
        "format": "wasm",
        "capabilities": ["logger.info"],
    },
)
```

The concrete WASM payload may be supplied through the registration overload used by
the plugin; metadata `format`/`kind`/`language` selects the sandbox kind. A script
that lacks a declared capability is registered but not auto-started until the
grant set includes it.

## Convenience capabilities

### Raycast and entities

```python
hit = await session.raycast(max_distance=64.0, include_fluids=False)
entities = await session.entities_list({"radius": 16, "limit": 32})
filtered = await session.entities_query({"type": "zombie", "alive": True})
```

Raycast result includes `hit`, `type`, `x/y/z`, and either `block` or `entity`
details; a miss reports `hit: false`, `type: "miss"`.

Entity queries accept `type`, `types`, `name`, `radius`/`max_distance`,
`min_distance`, `alive`, `include_self`, `sort_distance`, `limit`, and
`max_checks`. The result includes `count`, `entities`, `checked`, `truncated`, and
an `origin` position.

### Particles

```python
await session.particles_spawn(
    "minecraft:flame",
    x=100, y=65, z=200,
    count=10, spread=1.0,
    vx=0.0, vy=0.1, vz=0.0,
)
```

Position defaults to the client's view if omitted. The capability returns the
number of particles spawned.

### Metrics

```python
metrics = await session.metrics_get()
```

Fields include FPS, ping, JVM memory used/total/max (bytes and MB), memory
percentage, entity/player counts, and a client timestamp.

## Runtime capability requests

Request additional capabilities after initialization:

```python
await client_mod.request_permissions(
    player,
    ["audio.play"],
    reason="Play the notification sound",
    remember_prompt=True,
)
```

The client opens the custom consent screen; accepted capabilities can be
remembered per server. Scripts only call this when they need new access—normal
script metadata is requested automatically on join.

## Client preferences

```python
await session.client_pref_set("hud.scale", 1.25)
scale = await session.client_pref_get("hud.scale")
```

Preferences are stored by the client, scoped to the client's configuration. They
are not server-side `Config` or `State`.

## UI prompt

```python
decision = await session.ui_prompt_confirm(
    "Apply changes?",
    message="This changes your HUD layout.",
    remember_option=False,
    timeout_ms=10_000,
)
# {"status": "ok", "result": {"accepted": ..., "remember": ..., "timed_out": ...}}
```

The client clamps the wait to 30 seconds. A timeout returns `timed_out: true` with
`accepted: false`.

## Audio streams

`stream_audio_file` starts an `audio.stream.start` capability, decodes audio with
`ffmpeg` unless the file is WAV, and sends PCM chunks:

```python
result = await session.stream_audio_file(
    "music/theme.wav",
    stream_id="theme",
    sample_rate=48000,
    channels=2,
    chunk_size=4096,
    stop_when_done=True,
)
```

Non-WAV files require `ffmpeg` on the server; otherwise the method returns
`NO_FFMPEG`. Use `stream_audio_generator` for an async PCM producer.

Stream controls:

```python
await session.audio_stream_set_volume("theme", 0.5)
await session.audio_stream_pause("theme")
await session.audio_stream_resume("theme")
```

## Microphone and voice status

The following methods exist for the API surface:

```python
await session.mic_level_subscribe("mic1", interval_ms=250)
await session.mic_level_unsubscribe("mic1")
await session.mic_vad_set(True, threshold=0.02, min_speech_ms=200)
await session.voice_subscribe("voice1", source_player=None, mix=False)
await session.voice_unsubscribe("voice1")
```

**The current client implementation is stubbed:** these calls acknowledge state,
but there is no microphone capture, level emission, or voice transport yet. Do not
claim working audio capture/voice from a successful result. See
[Audio & Voice](audio.md).

## Request data

Register values the client can fetch with `pjb.request(key)`:

```python
await client_mod.register_request_data("server_name", "My Server")
# later
await client_mod.unregister_request_data("server_name")
```

These operate on the client mod service rather than a single player session.

## Server-list status registration

Register a resource served to client scripts:

```python
await client_mod.register_resource("config.json", b'{"theme":"dark"}', "application/json")
```

`register_permissions` and `register_status_permissions` feed the same unified
permission registry used for join synchronization and the status response:

```python
await client_mod.register_status_script(
    "hud",
    source,
    capabilities=["draw.2d.text", "draw.2d.update"],
    metadata={"format": "js"},
)

await client_mod.register_permissions(["chat.send.client"])
```

Remove entries with `unregister_status_script(name)`,
`unregister_permissions(capabilities)`, and `unregister_resource(name)`.

The status response includes `scripts` (name/source/metadata/capabilities) and
`permissions`. These are advertisements; the scripts still follow the normal
registration/permission flow on join.

### `@client_mod.on_status_request`

```python
from bridge.extensions.client_mod import RichMotdText, RichLine, RichSpan, RichGradient, StatusResponse

@client_mod.on_status_request
def status_ping(event):
    return StatusResponse(
        server_name="My Server",
        motd=RichMotdText(
            lines=[
                RichLine(spans=[RichSpan("Welcome", color="gold", bold=True)]),
                RichLine(text="Rich text line", gradient=RichGradient("#55ffff", "#ff55ff")),
            ],
            background=base64_png,
        ),
        favicon=base64_png,
    )
```

The handler return value is sent back as the custom status response. Fields
override the configured defaults for that request; `extra` can supply additional
status keys. Returning a dict is also accepted. `event.data["remote"]` and
`event.data["client"]` identify the requester.

Handlers have a short bounded window (default 50 ms,
`client-mod.server-list.status-event-wait-ms`) to respond. Register advertised
scripts/permissions with the methods above if they should also appear in the
response.

## Client data events

```python
@client_mod.on_client_data
def on_data(event):
    print(event.channel, event.data)
    # event.raw contains the original bridge payload
```

The handler receives `channel`, `data`, and `raw`. It is invoked for
`client_mod_data` events emitted by the client/plugin. Use `session.data()` to
send replies.

## Permission change events

```python
@client_mod.on_permission_change
def on_permissions(event):
    ...
```

Use this to react when a player grants/revokes capabilities; re-register or start
pending scripts as appropriate.

## Cleanup expectations

- Stop/remove scripts when they are no longer needed.
- Destroy menus, textures, and draw handles explicitly if they should not persist
  for the session.
- On disconnect, client sandboxes and UI state are destroyed; server code must not
  assume the session survives reconnect.
- Always gate capability calls on `is_available()` and handle timeout/denied
  results.

## Related pages

- [Scripting](scripting.md) — client-side JavaScript API
- [Capabilities](capabilities.md) — permission names
- [Events](events.md) — client event subscriptions
- [Protocol & Security](protocol.md) — handshake and frame details
