---
title: Events — Input
subtitle: Keyboard and mouse event subscriptions
---

# Events — Input

Key and mouse events require an explicit subscription before they are delivered.

```js
pjb.call("events.keydown", { key: "K" });
pjb.call("events.keyup", { key: "K" });

pjb.on("keydown", payload => {
  // payload.key, payload.key_code
});
```

Keys use GLFW names such as `key.keyboard.k`, or a numeric key code. Unsubscribe:

```js
pjb.call("event.subscriptions.off", { event: "keydown", key: "K" });
```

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
