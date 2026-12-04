---
title: Your first client script
subtitle: Register a small JavaScript feature from a Python server script
---

# Your first client script

This walkthrough creates a client script from a server-side Python module.
Python registers the source; PJBClient runs it on the player's machine.

> **Execution flow:** Python registers the script → the server distributes it
> → PJBClient checks permissions → the client starts the JavaScript.

The example deliberately uses a narrow permission set and a simple event.

## 1. Create the client script

The client runtime exposes a global object named `pjb`. Use it for capability
declarations, event handlers, logging, and client features.

~~~javascript
pjb.capabilities([
    "logger.info",
    "keybinds.register",
    "events.keybind"
]);

const log = pjb.logger("key-demo");

pjb.keybinds.register("key-demo", "K", () => {
    log.info("K was pressed");
});
~~~

The capability list tells the client which permissions the script uses.
`pjb.keybinds.register()` registers the K shortcut and runs its callback when
the player presses it.

The player still has to grant the required capabilities. Calling
`pjb.capabilities()` does not bypass the consent screen.

## 2. Register it from Python

Place this code in a server-side Python script:

~~~python
from bridge.client_mod import client

KEY_DEMO = r'''
pjb.capabilities([
    "logger.info",
    "keybinds.register",
    "keybinds.unregister",
    "events.keybind"
]);

const log = pjb.logger("key-demo");

pjb.keybinds.register("key-demo", "K", () => {
    log.info("K was pressed");
});
'''

client.scripts.register(
    "key-demo",
    KEY_DEMO,
    auto_start=True,
    capabilities=[
        "logger.info",
        "keybinds.register",
        "events.keybind",
    ],
    metadata={"description": "Log a key press on the client"},
)
~~~

The script name is the server-side registration identity. Use a stable,
server-local name rather than generating a new name each time the Python
module loads.

Metadata is descriptive and can carry additional script information. The
required capabilities should be declared both in registration metadata and
in the client source so the server can advertise requirements and the client
can validate actual calls.

## 3. Check the client session

A player may be online without a usable PJBClient session. Check before
performing optional work that depends on a response from the client.

~~~python
session = client.session(player)

if await session.is_available():
    await session.sync_scripts()
else:
    player.send_message(
        "This feature requires the PJBClient Fabric mod."
    )
~~~

Scripts registered before a player joins are synchronized as part of the
normal join flow. Synchronize again when a script is registered while the
player is already connected.

## 4. Know what survives a restart

The server registration and the currently running client process are
different things.

- Registration gives the script a durable identity and source revision.
- Auto-start asks the client to start it when its requirements are satisfied.
- Stop ends the current execution without removing the registration.
- Unregister removes the registration so it is no longer restored on join.
- A new source revision is picked up on a later client join.

The Python module does not own the lifetime of the client script. Reloading
reloading this Python file doesn't remove the client registration.

See [Script lifecycle](../scripting/lifecycle.md) for the full state model.

## 5. Handle unavailable or denied access

A feature should degrade cleanly when the player declines a permission or has
not installed PJBClient. Do not keep retrying a denied operation on every
tick.

~~~python
from bridge.client_mod import (
    PermissionDeniedError,
    SessionUnavailableError,
    client,
)

session = client.session(player)

try:
    if await session.is_available():
        result = await session.world.raycast(max_distance=32.0)
        player.send_message(
            f"Client hit: {result.get('type', 'unknown')}"
        )
except SessionUnavailableError:
    player.send_message("PJBClient is not connected.")
except PermissionDeniedError:
    player.send_message("This feature needs client raycast permission.")
~~~

For optional features, an unavailable or denied capability should usually
disable only that feature. It should not break unrelated server gameplay.

## 6. Send feature-specific data

Use a typed client wrapper for a standard PJB feature. For feature-specific
state, use a custom message channel with an explicit payload:

~~~python
await session.send_data(
    "example:settings",
    {"theme": "dark", "show_hud": True},
)
~~~

The client can receive the message through its custom-data event. The channel
name and payload schema belong to the feature author. See
[Communication](../api/communication.md).

## 7. Explore the rest of the API

Once the first script works, explore:

- [Events](../api/events.md) for ticks, chat, input, and custom events.
- [World APIs](../api/world.md) for raycasts, entities, particles, and metrics.
- [Rendering](../api/rendering.md) for HUD elements, images, and animations.
- [UI](../api/ui.md) for interactive client-side menus.
- [Permissions](../security/permissions.md) for data access and player consent.

The example is intentionally small. Real client features should have a clear
startup policy, a minimal capability set, and a defined cleanup path.
