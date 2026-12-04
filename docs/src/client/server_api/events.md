---
title: Server and client events
subtitle: Receive custom client data and permission changes in Python
---

# Server and client events

The Python client event hub receives notifications from connected PJBClient
instances. It is accessed through `client.events`.

A client-originated notification is not a Bukkit event. It has its own
payload, channel, and sender identity.

## Receive custom data

Register a handler with `on_data`:

~~~python
from bridge.client_mod import Event, JsonObject, client

@client.events.on_data
def on_client_data(event: Event[JsonObject]) -> None:
    if event.channel != "example:settings":
        return

    if event.sender is None:
        return

    show_hud = event.data.get("show_hud")
    if isinstance(show_hud, bool):
        update_hud_preference(event.sender, show_hud)
~~~

The handler runs when a client sends a custom data message. It should validate
the payload and avoid blocking on expensive work.

## Event fields

An `Event` provides the following fields:

| Field | Meaning |
| --- | --- |
| `channel` | Application channel name, or `None` if no channel applies |
| `data` | Decoded payload mapping |
| `raw` | Original bridge payload for diagnostics |
| `sender` | Player identity associated with the sending client, when known |

The payload is decoded data. It is not a live object proxy and does not update
when the sender changes local state.

## Permission-change notifications

Use `on_permission_change` to react when a player's active grants change:

~~~python
@client.events.on_permission_change
def on_permissions_changed(event: Event[JsonObject]) -> None:
    player_name = event.data.get("player")
    granted = event.data.get("capabilities", [])

    refresh_client_feature_access(player_name, granted)
~~~

A permission-change event is useful for updating server-side feature state.
It is not a replacement for checking permission before making a protected
client call. A player's grant can change between a notification and a later
operation.

## Event lifetime

The handler is owned by the Python script that registered it. Unloading that
Python script removes the handler according to the normal Python script
lifecycle.

The client script itself has an independent lifetime. Unloading a Python
module must not implicitly unregister client programs that it previously
registered.

Do not register the same event handler repeatedly from a per-tick callback.
Register it once during module loading and let it handle subsequent events.

## Multiple features

A server may have multiple scripts interested in client messages. Filter by
channel and validate the sender before processing a payload.

Prefer a single event handler that routes related channel names to dedicated
functions when that keeps registration ownership clear.

Do not let one event handler consume or suppress the event for another
handler unless the event API explicitly defines such behavior.

## Validation

Client-originated payloads are untrusted input. Validate data types, string
lengths, numeric ranges, and expected versions before using the payload.

Never trust a client event to prove that a transaction, inventory change, or
gameplay action succeeded. The server must validate authoritative state using
its own APIs.

## Timeouts and handler cost

Client event handlers should perform bounded work. If an event triggers a
remote client call, consider the session timeout and whether the feature can
continue asynchronously.

A timeout does not imply that the client failed to process the original
message. Do not send duplicate non-idempotent actions blindly.

## Disconnects

A client disconnect invalidates the active session and its pending requests.
The server should clear session-specific transient feature state, while
preserving registry entries that are intended to survive reconnects.

Use the player lifecycle events for join and quit handling; do not rely on a
custom-data event as a disconnect notification.
