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

Use `pjb.on` to attach a local handler and `pjb.off` to remove it:

~~~javascript
function onTick(event) {
    updateFeatureState(event);
}

pjb.on("tick", onTick);

// Remove the same handler when it is no longer needed.
pjb.off("tick", onTick);
~~~

Handlers receive a structured payload. The payload is data owned by the
event; it is not a live Minecraft object reference.

## Available event families

The client event API includes:

| Event | Meaning | Typical use |
| --- | --- | --- |
| `tick` | Client tick notification | Update game-state-driven features |
| `frame` | Render-frame notification | Lightweight animation or frame-synchronized work |
| `chat` | A message shown in client chat | Local notifications or message parsing |
| `command` | A locally observed command event | Feature-specific command handling |
| `keybind` | A PJB keybind was activated | Named feature controls |
| `custom_recv` | Custom data arrived from the server | Feature synchronization |
| `menu_click` | A PJB UI component was activated | Menu callbacks |
| `microphone.level` | Microphone level measurement | Voice indicators |
| `voice` | Voice-related notification | Voice UI |

An event is available only when its source is active and the required
capability is granted. Some events are limited to particular screens or
client states.

## Keyboard shortcuts

Use the keybind wrapper when a feature needs a named keyboard shortcut:

~~~javascript
pjb.capabilities(["keybinds.register", "keybinds.unregister", "events.keybind"]);

pjb.keybinds.register("toggle-hud", "H", () => {
    toggleHud();
});

// Remove the keybind when the feature is disabled.
pjb.keybinds.unregister("toggle-hud");
~~~

The keybind appears in the client's controls. Its callback runs when the
player activates it. `pjb.on` alone only attaches a handler to events the
host already emits.

## Event payloads

Payloads are plain structured data. Prefer documented fields and validate
optional values.

A key event may provide a key name, key code, and modifier state. A mouse
event may provide button state or logical pointer coordinates. A chat event
may provide the rendered message text.

Do not depend on an undocumented payload field merely because a particular
client build happens to include it.

## Tick and frame events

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

Ticks and frames are high-frequency events, so keep their handlers lightweight.
Move large scans, image decoding, and server requests out of those callbacks.

When the host exposes separate start and end phases, the event name identifies
which phase fired. A script doesn't need to infer the phase from callback order.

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

## Pointer interaction

Use [Client UI](ui.md) for buttons, menus, and other pointer-driven
interactions. Event handlers receive notifications from the host; attaching
a `pjb.on` callback does not independently enable raw mouse observation.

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

## Handler ordering and errors

PJB should deliver every event to every registered handler unless that
registration explicitly opts into documented rate limiting. Silent dropping
is not an overload strategy.

An exception in one handler is attributed to its owning script. It can't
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

The timer belongs to the current execution. PJB cancels or discards it
when the script stops.

## Cleanup

Retain the identities needed to unsubscribe handlers and sources. Cleanup
must run on normal stop, script failure, unregister, disconnect, and
permission revocation.

A handler that remains attached after its script has stopped is a lifecycle
bug: it can run stale code, hold resources, or observe data the player no
longer authorized the server to access.
