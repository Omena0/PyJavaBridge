---
title: Authoring client scripts
subtitle: JavaScript entry points, events, timers, and capability calls
---

# Authoring client scripts

Client scripts are JavaScript programs executed by PJBClient. The runtime
provides a global `pjb` object. Use that object instead of importing Fabric
classes or calling Minecraft internals directly.

The host API is the supported boundary between a script and the client.

## Script entry point

A script starts by executing its source. Top-level initialization is suitable
for creating local state, registering event handlers, and declaring the
capabilities the program needs.

~~~javascript
pjb.capabilities([
    "logger.info",
    "events.keydown"
]);

const log = pjb.logger("my-feature");

log.info("script initialized");
~~~

Module-level variables belong to the current execution. A restart creates
fresh JavaScript state; use `pjb.storage` for values that need to persist.

## Declaring capabilities

Declare the operations the script needs before using them:

~~~javascript
pjb.capabilities([
    "logger.info",
    "raycast.cast",
    "draw.2d.text"
]);
~~~

This declaration is part of the script's permission requirements. It is not a
grant, and it does not make an otherwise unavailable capability available.
The player grants capabilities to the connected server.

The server registration should carry the same required capability list. That
lets the server advertise requirements before the player joins and lets the
client decide whether an auto-start script is eligible to run.

See [Capabilities](../security/capabilities.md) and
[Permissions](../security/permissions.md).

## Use the feature wrappers

The JavaScript API exposes focused helpers for common operations. These are
the normal way to use the client API.

| Task | Wrapper |
| --- | --- |
| Raycast | `pjb.raycast(options)` |
| Nearby entities | `pjb.entities.list(options)` or `pjb.entities.query(options)` |
| 2D and 3D drawing | `pjb.draw_2d` and `pjb.draw_3d` |
| Client metrics | `pjb.metrics.get()` |
| Audio and microphone | `pjb.audio`, `pjb.audioStream`, and `pjb.microphone` |
| Script lifecycle | `pjb.script.control.start/stop/reload(name)` |
| UI and textures | `pjb.ui` and `pjb.texture` |

For example, a raycast uses the dedicated wrapper:

~~~javascript
pjb.capabilities(["raycast.cast"]);

const hit = pjb.raycast({
    max_distance: 32,
    include_fluids: false
});

if (hit.hit) {
    pjb.logger("target").info("Hit " + hit.type);
}
~~~

Wrapper calls return the operation result. A denied capability or failed
operation raises an error with a diagnostic code and message.

## Event handlers

Use `pjb.on(event, handler)` to react to client events. The handler receives
the payload for that event.

~~~javascript
function onChat(event) {
    pjb.log("Chat: " + event.text);
}

pjb.on("chat", onChat);

// Later, when this handler is no longer needed:
pjb.off("chat", onChat);
~~~

Common event families include:

| Event | Typical data |
| --- | --- |
| `tick` | Client tick time or tick metadata |
| `frame` | Render-frame metadata |
| `chat` | Client-visible chat text |
| `command` | Command name, arguments, and raw input |
| `keydown` / `keyup` | Keyboard input |
| `keybind` | Activation of a registered PJB keybind |
| `mouse_move` | Pointer movement |
| `mouse_button` | Mouse-button input |
| `custom_recv` | A message received from the server |
| `menu_click` | Interaction with a PJB menu component |

The exact payload belongs to the event's documented contract. Do not rely on
undocumented Minecraft objects being present inside an event.

Handlers should be short. Move expensive work out of a high-frequency tick
or frame callback, and avoid sending a capability request for every rendered
frame unless the operation genuinely belongs there.

## Keyboard shortcuts

Use the keybind wrapper for a named shortcut. It registers the client control
and invokes the callback when the player activates it.

~~~javascript
pjb.capabilities(["keybinds.register", "keybinds.unregister", "events.keybind"]);

pjb.keybinds.register("toggle-hud", "H", () => {
    pjb.logger("hud").info("HUD toggled");
});

// Remove the keybind when the feature is disabled.
pjb.keybinds.unregister("toggle-hud");
~~~

A named keybind avoids polling all keyboard input on every tick.

## Keybinds

A keybind gives a feature a named control rather than requiring it to observe
all keyboard input:

~~~javascript
pjb.capabilities([
    "keybinds.register",
    "keybinds.unregister",
    "events.keybind"
]);

pjb.keybinds.register("toggle-hud", "H", () => {
    pjb.logger("hud").info("HUD toggled");
});

// During cleanup:
pjb.keybinds.unregister("toggle-hud");
~~~

A registration should use a stable identifier and document the action it
performs. A keybind belongs to the script that registered it and must be
removed when that execution ends.

## Timers

The client host exposes timer helpers for delayed and repeated work:

~~~javascript
const timeout = pjb.setTimeout(() => {
    pjb.log("Delayed work");
}, 1000);

const interval = pjb.setInterval(() => {
    pjb.log("Periodic work");
}, 500);

// Cancel either timer by its returned identifier.
pjb.clearTimeout(timeout);
pjb.clearInterval(interval);
~~~

Timers belong to the execution that created them. Stopping that execution
cancels its timers.

Do not use a timer as a substitute for a game event when a real client tick,
frame, or input event exists.

## Logging

Use the PJB logger so messages are associated with the client script:

~~~javascript
const log = pjb.logger("combat-overlay");

log.info("Overlay ready");
log.warn("Target is outside the visible range");
log.error("Could not update the component");
~~~

The shorthand `pjb.log(...)` is useful for short diagnostics. Avoid logging
every frame or printing large payloads during normal gameplay.

## Player and inventory access

The host provides structured helpers for client-side player state and
inventory operations:

~~~javascript
const player = pjb.Player();

const position = player.pos;
const health = player.health;

const inventory = pjb.inventory();
const slots = inventory.list();
~~~

These operations are protected by field- or operation-specific capabilities.
A script that only draws a HUD should not request inventory access.

Treat returned values as data snapshots. A later event or player action may
change the underlying game state; read it again when freshness matters.

## Local storage and preferences

Use the script storage API for values that belong to the script:

~~~javascript
pjb.storage.set("overlay-enabled", true);

const enabled = pjb.storage.get("overlay-enabled");
const keys = pjb.storage.list();

pjb.storage.delete("overlay-enabled");
~~~

Client preferences are a separate key/value surface intended for client
settings rather than script-private implementation state:

~~~javascript
pjb.client.pref.set("theme", "dark");
const theme = pjb.client.pref.get("theme");
~~~

Do not store secrets in either facility. Their persistence and scope are
described in [Storage](../api/storage.md).

## Error handling

A capability may fail because the player denied its permission, the client
world is unavailable, an argument is invalid, or the feature cannot complete:

~~~javascript
try {
    const result = pjb.raycast({ max_distance: 24 });
    pjb.log("Raycast result: " + JSON.stringify(result));
} catch (error) {
    pjb.logger("raycast").warn(
        "Raycast unavailable: " + String(error.message || error)
    );
}
~~~

Handle failures at feature boundaries. Do not catch and ignore errors around
the entire script body: doing so makes a partially initialized script look
healthy.

## A maintainable script

A client script should declare only the capabilities it uses, give event
handlers names, retain timer and component handles for cleanup, and keep
application messages versionable.

Avoid direct access to private host fields such as internal dispatch methods.
Those are runtime implementation details and are not a supported API.
