---
title: Events — Tick, Frame, Chat, Command
subtitle: Always-delivered client events
---

# Events — Tick, Frame, Chat, Command

These events are delivered automatically to local `pjb.on` handlers. No subscription capability is required.

### `tick`

```js
pjb.on("tick", () => {
  // fired once per client tick
});
```

### `frame`

```js
pjb.on("frame", () => {
  // fired during HUD rendering
});
```

### `chat`

```js
pjb.on("chat", payload => {
  // payload.text: plain chat text
});
```

Payload: `{ text: string }`.

### `command`

```js
pjb.on("command", payload => {
  // payload.command, payload.args, payload.raw
});
```

Payload: `{ command: string, args: string[], raw: string }`.

`pjb.commands.register(name, handler)` filters these to `/pjb <name> ...`.
