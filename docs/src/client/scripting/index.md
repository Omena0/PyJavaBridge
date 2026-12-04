---
title: Client Scripting
subtitle: Core pjb API reference
---

# Client Scripting

Core `pjb` API: capabilities declaration, logging, timers, local events, chat, commands, keybinds, player, preferences, storage, inventory, resources, textures, animation, script control, custom network data, and error handling.

---

## Capabilities declaration

```js
pjb.capabilities(["draw.2d.text", "draw.2d.update", "logger.info"]);
```

Declare every capability the script uses. `pjb.declare(...)` is an alias. Declaration does not grant permission by itself; the server/client permission flow must also grant the names. A call whose capability is missing throws an error with `code: "PERMISSION_DENIED"`.

---

## Logging

```js
pjb.log("hello");                 // info level
const log = pjb.logger("MyAddon");
log.info("started");
log.warn("low health");
log.error("failed");
```

Logger operations require the corresponding `logger.info`, `logger.warn`, or `logger.error` permission. Keep successful-run logging concise.

---

## Timers

```js
const id = pjb.setTimeout(() => pjb.log("later"), 500);
pjb.clearTimeout(id);

const repeat = pjb.setInterval(() => pjb.log("tick"), 1000);
pjb.clearInterval(repeat);
```

Timers advance on client ticks. A handler that throws is caught and logged; it does not stop other handlers.

---

## Local events

```js
pjb.on("tick", () => { /* ... */ });
pjb.off("tick", handler);
pjb.emit("custom-local-event", value);
```

Tick, frame, chat, command, and menu-click events are delivered automatically. Input and custom network events additionally need their subscription capability.

---

## Player

```js
const me = pjb.Player();
me.pos;           // {x, y, z}
me.health;
me.name;
me.setYaw(90);
```

Player fields are separate permissions: reads need `player.<field>` and writes need `player._rw.<field>`. Request both:

```js
pjb.capabilities(["player.pos", "player._rw.pos"]);
```

---

## Preferences

```js
await pjb.client.pref.set("hud.scale", 1.25);
const scale = await pjb.client.pref.get("hud.scale");
await pjb.client.pref.set("hud.scale", null);
```

Preference access requires `client.pref.get` or `client.pref.set`.

---

## Storage

```js
await pjb.storage.set("theme", "dark");
const theme = await pjb.storage.get("theme");
await pjb.storage.delete("theme");
const keys = await pjb.storage.list();
```

Storage requires `storage.set/get/delete/list`.

---

## Inventory

```js
const inv = pjb.inventory();
const items = await inv.list();
const slot3 = await inv.get(3);
await inv.set(3, item);
await inv.clear();
```

Inventory access requires `inventory.list/get/set/clear`.

---

## Resources

Server scripts can register resources; client scripts fetch them by name:

```js
const resource = await pjb.resources.fetch("config.json");
// { name, hash, content_type, data } where data is base64
```

`resources.fetch` is a permission. Resources are synchronized with the script manifest and cached per server.

---

## Textures

```js
const tex = pjb.texture.upload({ handle: "status", image: base64Png });
pjb.texture.destroy("status");
```

Texture upload requires `texture.upload`. Destroy requires `texture.destroy`.

---

## Animation

```js
const anim = pjb.animate.start({
  target: label.handle,
  property: "font_size",
  from: 9,
  to: 18,
  duration_ms: 500
});
pjb.animate.stop(anim.animation_id);
```

Animation requires `animate.start` and `animate.stop`.

---

## Custom network data

```js
pjb.network.send("my_channel", { hello: true });
```

Sending requires `network.custom.send`. Receiving requires `events.network.custom_recv`.

---

## Script control

```js
pjb.script.control.start("my-hud");
pjb.script.control.stop("my-hud");
pjb.script.control.reload("my-hud");
```

Script control requires `script.control.start`, `script.control.stop`, or `script.control.reload`.

---

## Errors

```js
try {
  pjb.draw_2d.text({ text: "hello" });
} catch (err) {
  pjb.log(`${err.code}: ${err.message}`);
}
```

The client rejects blank, unknown, and unregistered capability calls with a structured error. Common codes include `PERMISSION_DENIED`, `INVALID_KEY`, `INVALID_BIND`, `WORLD_UNAVAILABLE`, `CAMERA_UNAVAILABLE`, `HANDLE_NOT_FOUND`.
