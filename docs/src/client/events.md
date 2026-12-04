---
title: Client Events
subtitle: Event names, payloads, and subscriptions reference
---

# Client Events

`pjb.on(name, handler)` registers a local JavaScript handler. Handlers receive a single payload object and may be removed with `pjb.off(name, handler)`.

Event delivery differs by event:

| Event | Delivery | Requires subscription? |
|---|---|---|
| `tick` | Every client tick | No |
| `frame` | Every rendered frame | No |
| `chat` | Incoming chat text | No |
| `command` | Client command dispatch | No |
| `menu_click` | Menu component interaction | No |
| `keydown` / `keyup` | Raw key transitions | Yes |
| `keybind` | Registered keybind press | Yes (register keybind) |
| `mouse_move` / `mouse_button` | Mouse activity | Yes |
| `network.custom_recv` | Server custom data | Yes |

The subscription calls themselves require the corresponding event capabilities; see [Capabilities](capabilities.md).

---

## Payloads

### `tick`

```js
pjb.on("tick", () => {
  // fired once per client tick
});
```

Payload is an empty object. Use this for animation/game state, not per-frame drawing.

### `frame`

Payload is an empty object. Fired during HUD rendering; keep handlers cheap.

### `chat`

```js
pjb.on("chat", payload => {
  // payload.text: plain chat text
});
```

Payload:

| Field | Type | Meaning |
|---|---|---|
| `text` | string | Incoming chat text |

### `command`

```js
pjb.on("command", payload => {
  // payload.command, payload.args, payload.raw
});
```

Payload:

| Field | Type | Meaning |
|---|---|---|
| `command` | string | Command name |
| `args` | string[] | Parsed arguments |
| `raw` | string | Original command text |

`pjb.commands.register(name, handler)` filters these to `/pjb <name> ...` and provides the same payload.

### `menu_click`

Convenience menu component handlers receive interaction payloads. Common fields:

| Field | Meaning |
|---|---|
| `type` | Interaction type, e.g. `mousedown`, `dropdown_select` |
| `menu` | Menu handle |
| `comp` / `component` | Component handle |
| `x`, `y` | Pointer position |
| `index`, `value` | Selection data for dropdown/list interactions |

The convenience `menu.add_*(..., fn)` helpers filter by component handle and call `fn(payload)`.

### `keydown` / `keyup`

Subscribe:

```js
pjb.call("events.keydown", { key: "K" }); // requires events.keydown
pjb.call("events.keyup", { key: "K" });

pjb.on("keydown", payload => {
  // payload.key, payload.key_code
});
```

Keys use GLFW names such as `key.keyboard.k`, or a numeric key code. Unsubscribe with `event.subscriptions.off`:

```js
pjb.call("event.subscriptions.off", { event: "keydown", key: "K" });
```

Payload: `{ event, key, key_code }` for outbound events; unsubscription returns `{ event, key_code, subscribed: false }`.

### `keybind`

```js
pjb.keybinds.register("ability", "key.keyboard.r", payload => {
  // payload.bind
});
```

Registered keybinds emit `{ event: "keybind", bind }` when pressed. Unregister with `pjb.keybinds.unregister("ability")` (requires `keybinds.unregister`).

### `mouse_move`

```js
pjb.call("events.mouse.move", { subscribe: true, throttle_ms: 50 });
pjb.on("mouse_move", payload => {
  // payload.dx, payload.dy, payload.x, payload.y
});
```

Subscription options: `subscribe` (default true), `throttle_ms` (0 or more). Unsubscribe with `event.subscriptions.off` and `event: "mouse_move"`.

### `mouse_button`

```js
pjb.call("events.mouse.button", { button: "left", subscribe: true });
pjb.on("mouse_button", payload => {
  // payload.button, payload.pressed, payload.x, payload.y
});
```

Buttons: `left`, `right`, `middle`, or a numeric GLFW button code.

### `network.custom_recv`

```js
pjb.call("event.subscriptions.on", { event: "network.custom_recv" });
pjb.on("network.custom_recv", payload => {
  // payload.channel, payload.payload
});
```

The client also handles `audio_stream_control` and `audio_stream_chunk` channels internally for stream playback; those chunks are not delivered as ordinary custom events.

---

## Subscriptions

```js
pjb.call("event.subscriptions.on", { event: "keydown", key: "K" });
pjb.call("event.subscriptions.off", { event: "keydown", key: "K" });
```

Supported subscription names are `keydown`, `keyup`, `keybind`, `network.custom_recv`, `mouse_move`, and `mouse_button`. Unsupported names return `EVENT_UNSUPPORTED`.

Tick/frame/chat/command/menu events do not have a subscription call; they are always dispatched to scripts that registered local handlers.

---

## Handler failures

Handlers run isolated from each other. An exception is logged and does not cancel other handlers or stop the script. Explicit asynchronous work should catch its own errors; unhandled promise rejections are not used to drive script lifecycle.

---

## Disconnect

On disconnect the client destroys sandboxes and pending state. Handlers and subscriptions do not survive a reconnect; the server must register scripts and request permissions again.
