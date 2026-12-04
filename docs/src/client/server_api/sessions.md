---
title: Player client sessions
subtitle: Address one player's PJBClient and use its capability namespaces
---

# Player client sessions

A `ClientSession` is the server-side handle for one player's client-mod
connection. Create it from a Bukkit/Paper player wrapper:

~~~python
from bridge.client_mod import client

session = client.session(player)
~~~

The handle is cheap to construct. It does not establish a connection, install
the Fabric mod, or imply that the player has accepted any permission.

## Check availability

A player may be online without a usable PJBClient session. Check availability
before offering optional client features:

~~~python
if not await session.is_available():
    player.send_message(
        "This feature requires the PJBClient Fabric mod."
    )
    return
~~~

A request made while the client is unavailable raises
`SessionUnavailableError`. Do not use a raw TCP connection or a successful
player lookup as proof that the PJB session is ready.

## Session structure

Feature areas hang from the session:

| Attribute | Purpose |
| --- | --- |
| `permissions` | Request, inspect, and test capability grants |
| `world` | Raycasts, entity queries, particles, and metrics |
| `audio` | Play and stream audio to the client |
| `microphone` | Capture and inspect the player's microphone |
| `voice` | Listen to a server-relayed player's microphone |
| `ui` | Present a confirmation prompt |
| `prefs` | Read and write client preferences |

The session also exposes generic methods for capability calls, custom data,
and script synchronization.

## Capability calls

Use a typed method when one exists:

~~~python
hit = await session.world.raycast(
    max_distance=32,
    include_fluids=False,
)
~~~

Use `call` for other documented capabilities:

~~~python
result = await session.call(
    "chat.send",
    {"message": "Hello from the server"},
)
~~~

Pass an optional `handle` when the capability operates on an existing
client-side resource. The handle must belong to the correct player session
and resource lifetime.

## Non-raising calls

Use `try_call` when the caller wants to branch on a typed result instead of
handling an exception:

~~~python
result = await session.try_call(
    "raycast.cast",
    {"max_distance": 16},
)

if result.is_ok:
    show_target(result.value)
else:
    show_unavailable_reason(result.error)
~~~

The result type preserves the underlying error. It does not turn a failure
into an empty result.

## Permissions

Permission queries operate on the active server session:

~~~python
granted = await session.permissions.current()

if await session.permissions.is_granted("raycast.cast"):
    hit = await session.world.raycast(max_distance=16)
~~~

To ask for a new grant, use `session.permissions.request`. Explain why the
feature needs the requested capabilities and handle a refusal as a normal
user choice.

The result of `current()` is a snapshot. The player may change permissions
after it has been returned, so the client must still enforce each protected
operation.

## Custom data

A session can send feature-specific data to its client:

~~~python
await session.send_data(
    "example:round_state",
    {
        "round": 4,
        "phase": "countdown",
        "seconds": 10,
    },
)
~~~

The client receives the message as a custom event. The channel name and
payload schema belong to the server feature.

A client-to-server message is delivered through `client.events.on_data`.
See [Server/client events](events.md).

## Script synchronization

Scripts registered before a player joins are synchronized during the normal
join flow. When a registration changes while the player is already connected,
request a manifest synchronization:

~~~python
client.scripts.register(
    "new-hud",
    SOURCE,
    auto_start=True,
    capabilities=["draw.2d.text"],
)

await session.sync_scripts()
~~~

Synchronization sends registration identity and content hashes. The client
reuses a matching cached source and fetches changed content as needed.

Do not use synchronization as a replacement for explicit unregister or
permission management.

## Timeouts

Remote operations accept a timeout in seconds. The process-wide default is
`client.defaults.timeout`; prompts use
`client.defaults.prompt_timeout`.

Set an explicit timeout when the feature has a different latency requirement:

~~~python
hit = await session.world.raycast(
    max_distance=32,
    timeout=0.5,
)
~~~

A timeout means the response did not arrive before the deadline. It does not
prove that the operation was never performed. Retry only when the operation
is safe to repeat or uses an idempotency key.

## Disconnect behavior

A session can become unavailable between an availability check and the next
operation. Treat that transition as normal.

On disconnect, active client executions end, connection-scoped state is
released, and server-side pending requests fail with a session-unavailable or
disconnected error. Durable registrations and client-owned persistent data
follow their separate lifecycle rules.
