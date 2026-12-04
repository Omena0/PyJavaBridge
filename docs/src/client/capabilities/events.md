---
title: Capabilities — Events
subtitle: event.subscriptions.on/off, events.* reference
---

# Capabilities — Events

| Capability | `pjb` entry point | Allows |
|---|---|---|
| `event.subscriptions.on` | `pjb.call("event.subscriptions.on", { event })` | Subscribe to input/network events |
| `event.subscriptions.off` | `pjb.call("event.subscriptions.off", { event })` | Unsubscribe |
| `events.keydown` | `pjb.call("events.keydown", { key })` | Raw key-down delivery for a key |
| `events.keyup` | `pjb.call("events.keyup", { key })` | Raw key-up delivery for a key |
| `events.keybind` | `pjb.keybinds.register(...)` | Keybind press delivery |
| `events.mouse.move` | `pjb.call("events.mouse.move", opts)` | Mouse movement delivery |
| `events.mouse.button` | `pjb.call("events.mouse.button", opts)` | Mouse button delivery |
| `events.network.custom_recv` | `pjb.call(...subscribe...)` | Receive custom server data |

```js
pjb.call("events.keydown", { key: "K" });
pjb.call("events.keyup", { key: "K" });

pjb.on("keydown", payload => {
  // payload.key, payload.key_code
});
```

Keys use GLFW names such as `key.keyboard.k`, or a numeric key code.

Mouse events:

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
