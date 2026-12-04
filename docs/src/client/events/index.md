---
title: Client Events
subtitle: Event names, payloads, and subscriptions reference
---

# Client Events

`pjb.on(name, handler)` registers a local JavaScript handler. Handlers receive a single payload object and may be removed with `pjb.off(name, handler)`.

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
| `network.custom_recv` | Receive custom server data | Yes |

The subscription calls themselves require the corresponding event capabilities; see [Capabilities](capabilities/index.md).

---

## Payloads

### `tick`

```js
pjb.on("tick", () => {
  // fired once per client tick
});
```

Payload: `{}`. Use this for animation/game state, not per-frame drawing.

### `frame`

Payload: `{}`. Fired during HUD rendering; keep handlers cheap.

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

`pjb.commands.register(name, handler)` filters these to `/pjb <name> ...`.

### `menu_click`

| Field | Meaning |
|---|---|
| `type` | Interaction type |
| `menu` | Menu handle |
| `comp` / `component` | Component handle |
| `x`, `y` | Pointer position |
| `index`, `value` | Selection data |

---

## `keydown` / `keyup`

```js
pjb.call("events.keydown", { key: "K" });
pjb.call("events.keyup", { key: "K" });

pjb.on("keydown", payload => {
  // payload.key, payload.key_code
});
```

Keys use GLFW names such as `key.keyboard.k`, or a numeric key code.

### Mouse events

```js
pjb.call("events.mouse.move", { subscribe: true, throttle_ms: 50 });
pjb.on("mouse_move", payload => {
  // payload.dx, payload.dy, payload.x, payload.y
});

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
