---
title: Client events
subtitle: React to the player's local game, input, and server messages
---

# Client events

Client events let a script react to game state changes without repeatedly
polling a capability. Use them for input, chat, client commands, ticks, frames,
and application messages from the server.

An event handler belongs to the client script execution that registered it.
Stopping that execution removes its handlers and subscriptions.

## Registering a handler

Use `pjb.on` to subscribe and `pjb.off` to remove a particular handler:

~~~javascript
function onKeyDown(event) {
    if (event.key === "K") {
        pjb.logger("keys").info("K pressed");
    }
}

pjb.on("keydown", onKeyDown);

// Remove the same handler when it is no longer needed.
pjb.off("keydown", onKeyDown);
~~~

Handlers receive a structured payload. The payload is data owned by the
event; it is not a live Minecraft object reference.

## Event catalogue

The target event families include:

| Event | Meaning | Typical use |
| --- | --- | --- |
| `tick` | Client tick notification | Update game-state-driven features |
| `frame` | Render-frame notification | Lightweight animation or frame-synchronized work |
| `chat` | A message shown in client chat | Local notifications or message parsing |
| `command` | A locally observed command event | Feature-specific command handling |
| `keydown` | A configured key was pressed | Hotkeys and input actions |
| `keyup` | A configured key was released | Hold-to-use controls |
| `keybind` | A PJB keybind was activated | Named feature controls |
| `mouse_move` | Pointer position changed | Cursor-aware UI |
| `mouse_button` | A mouse button changed state | Custom interactions |
| `custom_recv` | Custom data arrived from the server | Feature synchronization |
| `menu_click` | A PJB UI component was activated | Menu callbacks |
| `microphone.level` | Microphone level measurement | Voice indicators |
| `voice` | Voice-related notification | Voice UI |

An event family is only generated when its source is available and the script
has the corresponding capability. Do not assume every client emits every
event on every screen.

## Subscribing to event sources

Some events require a source subscription in addition to a local handler.

~~~javascript
pjb.capabilities(["events.keydown"]);
pjb.call("events.keydown", { key: "K" });

pjb.on("keydown", event => {
    pjb.logger("hotkey").info("Detected " + event.key);
});
~~~

For mouse movement, configure the subscription with a throttle suitable for
the feature. A cursor highlight does not need every raw device sample.

When a script no longer needs the source, remove the subscription. Stopping
the script must also release subscriptions owned by that execution.

## Event payloads

Payloads are plain structured data. Prefer documented fields and validate
optional values.

A key event may provide a key name, key code, and modifier state. A mouse
event may provide button state or logical pointer coordinates. A chat event
may provide the rendered message text.

Do not depend on an undocumented payload field merely because a particular
client build happens to include it.

## Ticks and frames

Use `tick` when work is tied to the game update lifecycle. Use `frame` only
for work that must follow rendering cadence.

~~~javascript
let ticks = 0;

pjb.on("tick", () => {
    ticks += 1;
    if (ticks % 20 === 0) {
        pjb.logger("timer").info("One second of game ticks elapsed");
    }
});
~~~

Tick and frame handlers must be lightweight. Do not synchronously perform
large scans, decode images, or send a server request on every callback.

If the host exposes separate start/end phases, the event name must identify
the phase. A script should not infer a phase from callback order.

## Keybinds

A keybind gives a feature a named control rather than requiring it to observe
all keyboard input.

~~~javascript
pjb.capabilities([
    "keybinds.register",
    "keybinds.unregister",
    "events.keybind"
]);

pjb.keybinds.register("toggle-hud", "H", event => {
    pjb.logger("hud").info("HUD toggled");
});

// During cleanup:
pjb.keybinds.unregister("toggle-hud");
~~~

A registration should use a stable identifier and document the action it
performs. A keybind belongs to the script that registered it and must be
removed when that execution ends.

## Mouse input

Mouse movement and button events are separate subscriptions. Avoid broad
input observation where a named UI callback or keybind is sufficient.

~~~javascript
pjb.capabilities(["events.mouse.move"]);

pjb.call("events.mouse.move", { subscribe: true, throttle_ms: 50 });

pjb.on("mouse_move", event => {
    // Use logical client GUI coordinates.
    pjb.draw_2d.update(cursorHandle, { x: event.x, y: event.y });
});
~~~

A high-frequency pointer handler should avoid allocating large objects or
issuing multiple host calls per sample.

## Server messages

A client script receives application messages through its custom event
surface:

~~~javascript
pjb.capabilities(["events.network.custom_recv"]);

pjb.on("custom_recv", event => {
    if (event.channel !== "example:settings") return;

    const settings = event.payload;
    if (typeof settings.show_hud === "boolean") {
        setHudVisible(settings.show_hud);
    }
});
~~~

The channel and payload schema are chosen by the feature author. Validate
fields before using them. See [Communication](communication.md).

## Handler ordering and failures

PJB should deliver every event to every registered handler unless that
registration explicitly opts into documented rate limiting. Silent dropping
is not an overload strategy.

An exception in one handler is attributed to its owning script. It must not
prevent unrelated scripts from receiving the same event.

The host should preserve the event's ordering contract for a given source.
Do not assume global ordering between independent sources unless the event
specification explicitly guarantees it.

## Asynchronous work

A handler can schedule later work through the supported task or timer API.
Do not block the client event loop while waiting for server responses.

~~~javascript
pjb.on("custom_recv", event => {
    if (event.channel !== "example:refresh") return;

    pjb.setTimeout(() => {
        refreshFeatureState();
    }, 0);
});
~~~

The timer remains execution-owned. It must be cancelled or discarded when
the script stops.

## Cleanup

Retain the identities needed to unsubscribe handlers and sources. Cleanup
must run on normal stop, script failure, unregister, disconnect, and
permission revocation.

A handler that remains attached after its script has stopped is a lifecycle
bug: it can run stale code, hold resources, or observe data the player no
longer authorized the server to access.
