---
title: Server and client communication
subtitle: Custom data channels, request data, and application protocols
---

# Server and client communication

PJB carries structured data between server-side Python and client scripts.
The feature author defines what each message means.

Not every communication need should become a remote procedure call. Use a
named capability for a standard client operation and a custom channel for
feature-specific messages.

## Server to client messages

A server script sends data to one player's client session:

~~~python
session = client.session(player)

await session.send_data(
    "example:settings",
    {
        "version": 1,
        "show_hud": True,
        "accent": "#55aaff",
    },
)
~~~

The client receives the message through the custom event surface:

~~~javascript
pjb.capabilities(["events.network.custom_recv"]);

pjb.on("custom_recv", event => {
    if (event.channel !== "example:settings") return;

    const data = event.payload;
    if (data.version !== 1) return;

    setHudVisible(Boolean(data.show_hud));
});
~~~

A server-to-client message is addressed to a player session. It should not be
broadcast accidentally when the feature intends to update only one player.

## Client to server messages

A client script sends a custom message through the network API:

~~~javascript
pjb.capabilities(["network.custom.send"]);

pjb.network.send("example:settings_changed", {
    version: 1,
    show_hud: false
});
~~~

Python handles incoming client data with `client.events.on_data`:

~~~python
from bridge.client_mod import Event, JsonObject, client

@client.events.on_data
def on_client_data(event: Event[JsonObject]) -> None:
    if event.channel != "example:settings_changed":
        return

    if event.sender is None:
        return

    # Validate the payload before using it.
    show_hud = event.data.get("show_hud")
    if isinstance(show_hud, bool):
        update_player_preference(event.sender, show_hud)
~~~

The event contains the channel, decoded payload, raw event, and sender when
known. The sender is a server-side identity supplied by the bridge, not a
field that the client should be allowed to spoof in its payload.

## Channel naming

Use a namespaced channel name to avoid collisions:

- `example:settings`
- `minigame:round_state`
- `hud:target_update`

Choose names that describe the data contract. Do not reuse the same channel
for unrelated payload shapes.

If a channel's schema may evolve, include an explicit version field. The
receiver should reject or ignore unsupported versions rather than attempting
to interpret an unknown payload.

## Document the payload

A message contract should document:

- The channel name and direction.
- The payload version.
- Required and optional fields.
- Value types and permitted ranges.
- The behavior when fields are absent or null.
- Whether message order matters.
- Whether duplicate messages are safe.
- How the receiver reports validation failures.

Prefer complete state updates when a receiver needs a consistent view.
Use small deltas only when the feature defines how a receiver recovers from
missed or out-of-order data.

## Requesting server data by key

For simple request/response data, the server can register values by key:

~~~python
await client.request_data.set(
    "example:welcome",
    {"message": "Welcome back", "version": 1},
)
~~~

A client script requests a registered value:

~~~javascript
const welcome = pjb.request("example:welcome");
pjb.logger("welcome").info(welcome.message);
~~~

A key lookup is appropriate for a small server-owned value that is safe to
return to any client with access to that key. Do not use it as an unrestricted
database query or expose sensitive player-specific information under a
globally guessable key.

Remove keys when the feature no longer needs them:

~~~python
await client.request_data.remove("example:welcome")
~~~

## Choose between a wrapper and a data channel

Use the feature wrapper for a standard PJB operation:

~~~javascript
pjb.capabilities(["raycast.cast"]);

const hit = pjb.raycast({ max_distance: 32 });
~~~

Use a custom channel when the application defines its own message:

~~~javascript
pjb.network.send("example:target_selected", {
    target_id: "npc-17"
});
~~~

Do not create a custom protocol merely to invoke an existing capability.
Likewise, do not add every application message as a new global capability.

## Delivery and ordering

Delivery and ordering depend on the message type. State updates use the
reliability and ordering guarantees documented for that channel; backpressure
is reported rather than silently dropping important changes.

High-frequency telemetry may opt into an explicitly lossy policy, but the
policy must be visible to the caller. A feature should not rely on every
individual frame update being delivered.

For state synchronization, prefer sequence numbers or monotonically increasing
revisions. The receiver can then discard stale data deliberately rather than
mistaking arrival order for state order.

## Payload ownership

A decoded message is a local data object. Mutating it does not mutate the
sender's original object.

The transport supports structured, serializable values. Avoid passing large
binary payloads through channels designed for small application messages;
register named resources for reusable content and use the audio stream
interface for PCM.

## Errors and timeouts

A send operation can fail because the player is unavailable, the request
times out, the payload is invalid, or the client rejects the operation.

Handle timeouts at the feature boundary. Retrying is safe only when the
operation is idempotent or when the message includes a stable operation ID.

Do not assume that a timed-out request was never processed. The client may
have completed the operation while the response was delayed or lost.

## Security

Application channels do not bypass capability permissions. A script still
needs the relevant capability to send or receive protected operations.

Validate all client-originated input on the server. A client is controlled by
the player and is not an authoritative source for game rules or transaction
results.

For server-to-client messages, send only data the player is authorized to
receive. A custom channel is a transport surface, not an access-control policy.
