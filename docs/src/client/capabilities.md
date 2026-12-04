---
title: Client Capabilities
subtitle: Permission names, entry points, and option reference
---

# Client Capabilities

Every client operation is permission-checked. The tables below list every capability registered by the client mod, its JavaScript entry point, the option fields it accepts, and what it allows. Capabilities are managed per player/session through the server request/prompt flow; they are never global.

> A script must include each capability it uses in `metadata.capabilities` and/or `pjb.capabilities([...])`. Calls without a granted permission throw an error.

---

## Drawing — 2D

| Capability | `pjb` entry point | Allows |
|---|---|---|
| `draw.2d.line` | `pjb.draw_2d.line(opts)` | Create/update a 2D line by handle |
| `draw.2d.rect` | `pjb.draw_2d.rect(opts)` | Create/update a 2D rectangle |
| `draw.2d.circle` | `pjb.draw_2d.circle(opts)` | Create/update a 2D circle |
| `draw.2d.text` | `pjb.draw_2d.text(opts)` | Create a text/HUD component |
| `draw.2d.update` | `handle.update(opts)` | Update an existing 2D component |
| `draw.2d.remove` | `handle.remove()` / `pjb.draw_2d.remove` | Remove a 2D component |
| `draw.2d.image.show` | `pjb.draw_2d.image.show(opts)` | Show a 2D image |
| `draw.2d.image.update` | `pjb.draw_2d.image.update(handle, opts)` | Update a 2D image |
| `draw.2d.image.remove` | `pjb.draw_2d.image.remove(handle)` | Remove a 2D image |

### `draw.2d.line`

```js
const line = pjb.draw_2d.line({
  x: 0.1, y: 0.1, x2: 0.9, y2: 0.1,
  width: 2, color: "#ff00ff00"
});
```

| Field | Type | Default | Meaning |
|---|---|---|---|
| `x` | number | 0 | Start X (normalized 0–1) |
| `y` | number | 0 | Start Y (normalized 0–1) |
| `x2` | number | 1 | End X (normalized 0–1) |
| `y2` | number | 1 | End Y (normalized 0–1) |
| `width` | number | 1 | Line width in pixels |
| `color` | string\|number | white | ARGB int or `#RRGGBB` / `#AARRGGBB` |
| `handle` | string | auto | Reuse an existing handle |

### `draw.2d.rect`

```js
const rect = pjb.draw_2d.rect({
  x: 0.2, y: 0.2, x2: 0.6, y2: 0.5,
  width: 2, corner_radius: 0.01, color: 0xffff8800
});
```

| Field | Type | Default | Meaning |
|---|---|---|---|
| `x` | number | 0 | Left edge (normalized 0–1) |
| `y` | number | 0 | Top edge (normalized 0–1) |
| `x2` | number | 1 | Right edge (normalized 0–1) |
| `y2` | number | 1 | Bottom edge (normalized 0–1) |
| `width` | number | 0 | Border width (0 = filled) |
| `corner_radius` | number | 0 | Corner radius (normalized 0–1) |
| `color` | string\|number | white | ARGB int or `#RRGGBB` / `#AARRGGBB` |
| `handle` | string | auto | Reuse an existing handle |

### `draw.2d.circle`

```js
const circle = pjb.draw_2d.circle({
  x: 0.5, y: 0.5, radius: 0.1, color: "0xff0000"
});
```

| Field | Type | Default | Meaning |
|---|---|---|---|
| `x` | number | 0.5 | Center X (normalized 0–1) |
| `y` | number | 0.5 | Center Y (normalized 0–1) |
| `radius` | number | 0.1 | Circle radius (normalized 0–1) |
| `color` | string\|number | white | ARGB int or `#RRGGBB` / `#AARRGGBB` |
| `handle` | string | auto | Reuse an existing handle |

### `draw.2d.text`

```js
const label = pjb.draw_2d.text({
  text: "Health",
  pos: [0.02, 0.08],
  font_size: 18,
  color: 0xffffffff
});

label.update({ text: "Health: 20", pos: { x: 0.02, y: 0.08 } });
label.remove();
```

| Field | Type | Default | Meaning |
|---|---|---|---|
| `text` | string | "" | Display text |
| `pos` | array\|object | [0,0] | `[x, y]` or `{x, y}`; alternatively `x`/`y` |
| `font_size` | number | 9 | Font units; minimum 1 |
| `color` | string\|number | white | ARGB int or `#RRGGBB` / `#AARRGGBB` |
| `handle` | string | auto | Reuse an existing handle |

`update` preserves omitted fields. `width`/`height` are returned in normalized window units when the window/text renderer is available.

`pjb.hud.text/update/remove` are compatibility aliases for the same 2D text operations.

### `draw.2d.image`

```js
const img = pjb.draw_2d.image.show({
  image: "minecraft:textures/block/stone.png",
  pos: [0.7, 0.05],
  width: 64,
  height: 64
});

img.update({ width: 96 });
img.remove();
```

| Field | Type | Default | Meaning |
|---|---|---|---|
| `image` | string | required | Texture identifier, base64 PNG, or raw image bytes |
| `pos` | array\|object | [0,0] | Position `[x, y]` or `{x, y}` |
| `width` | number | 64 | Image width in pixels |
| `height` | number | 64 | Image height in pixels |
| `handle` | string | auto | Reuse an existing handle |

`image` may be an existing texture identifier, a base64 PNG, or raw image bytes. The client registers dynamic textures under `pjb:`. `width`/`height` default to 64 and are clamped to at least 1.

Removal:

```js
pjb.draw_2d.remove(line);
pjb.draw_2d.remove(rect.handle);
```

Handles are strings. Passing a handle object is accepted by the JavaScript helpers. Reusing a handle replaces that primitive.

---

## Drawing — 3D

| Capability | `pjb` entry point | Allows |
|---|---|---|
| `draw.3d.line` | `pjb.draw_3d.line(opts)` | Create a 3D line |
| `draw.3d.rect` | `pjb.draw_3d.rect(opts)` | Create a 3D rectangle |
| `draw.3d.ball` | `pjb.draw_3d.ball(opts)` | Create a 3D ball/sphere |
| `draw.3d.text` | `pjb.draw_3d.text(opts)` | Create 3D text |
| `draw.3d.image` | `pjb.draw_3d.image(opts)` | Create a 3D image |

```js
pjb.draw_3d.line({ x: 0, y: 64, z: 0, x2: 10, y2: 65, z2: 10, width: 2 });
pjb.draw_3d.rect({ x: 0, y: 64, z: 0, x2: 2, y2: 66, z2: 2, color: 0xff00ff00 });
pjb.draw_3d.ball({ x: 5, y: 65, z: 5, radius: 2.5, color: 0x80ff0000 });

pjb.draw_3d.text({
  text: "Spawn", x: 0, y: 66, z: 0,
  font_size: 18, yaw: 0, pitch: 0
});

pjb.draw_3d.image({
  image: "minecraft:textures/block/stone.png",
  x: 0, y: 66, z: 0, width: 64, height: 64, yaw: 0, pitch: 0
});
```

3D ball radius is clamped to a safe range by the renderer. 3D remove uses the same `pjb.draw_2d.remove(handle)` helper: removal clears whichever draw state owns the handle.

Common 3D fields:

| Field | Type | Default | Meaning |
|---|---|---|---|
| `x`, `y`, `z` | number | player position | World coordinates |
| `x2`, `y2`, `z2` | number | — | End coordinates (lines/rects) |
| `radius` | number | 1 | Ball radius |
| `width` | number | 1 | Line/border width |
| `color` | string\|number | white | ARGB int or `#RRGGBB` / `#AARRGGBB` |
| `yaw`, `pitch` | number | 0 | Rotation angles |
| `font_size` | number | 18 | Text font size |

---

## Menus and UI

| Capability | `pjb` entry point | Allows |
|---|---|---|
| `ui.create` | `pjb.ui.create(opts)`, `pjb.menu(...)` | Create a client menu and add components |
| `ui.open` | `pjb.ui.open(handle)`, `menu.open()` | Open a menu |
| `ui.close` | `pjb.ui.close(handle)`, `menu.close()` | Close a menu |
| `ui.destroy` | `pjb.ui.destroy(handle)` | Destroy a menu and its components |
| `ui.prompt.confirm` | `pjb.ui.prompt.confirm(opts)` | Show a modal confirmation prompt |

Convenience menu operations have granular sandbox permissions: `menu.add_<type>`, `menu.add_tooltip`, `menu.open`, and `menu.close`. Granting `ui.create` also permits component creation through the convenience wrapper.

### Working menu construction

```js
const ui = pjb.ui.create({
  title: "My Menu",
  width: 0.6,
  height: 0.5,
  modal: true,
  components: [
    { id: "title", type: "label", text: "Settings", x: 0.05, y: 0.05 },
    { id: "apply", type: "button", text: "Apply", x: 0.05, y: 0.8, w: 0.25, h: 0.08 },
    { id: "volume", type: "slider", x: 0.4, y: 0.3, w: 0.5, min: 0, max: 100, value: 50 },
  ],
});

const buttonHandle = ui.components.apply;
pjb.ui.open(ui.handle);
pjb.on("menu_click", payload => {
  if (payload.comp === buttonHandle || payload.component === buttonHandle) {
    pjb.chat.send("apply");
  }
});

// Later:
pjb.ui.close(ui.handle);
pjb.ui.destroy(ui.handle);
```

`ui.create` result fields: `handle` for the menu and `components` mapping each descriptor `id` (or generated component handle) to its component handle.

### Component types and fields

| Type | Fields |
|---|---|
| `label` | `text`, `x`, `y` |
| `button` | `text`, `x`, `y`, `w`, `h`, `onClick` |
| `checkbox` | `text`, `x`, `y`, `checked`, `onChange` |
| `slider` | `x`, `y`, `w`, `min`, `max`, `value`, `onChange` |
| `textbox` | `x`, `y`, `w`, `text`, `onChange` |
| `progress` | `x`, `y`, `w`, `value` |
| `dropdown` | `x`, `y`, `w`, `options`, `value`, `onChange` |
| `listbox` | `x`, `y`, `w`, `h`, `items`, `onChange` |
| `image` | `x`, `y`, `w`, `h`, `texture` |
| `iconbutton` | `x`, `y`, `w`, `h`, `icon`, `onClick` |
| `toggle` | `text`, `x`, `y`, `checked`, `onChange` |
| `spinner` | `x`, `y`, `value`, `onChange` |
| `colorpicker` | `x`, `y`, `color`, `onChange` |
| `canvas` | `x`, `y`, `w`, `h` |
| `tabs` | `x`, `y`, `w`, `tabs` |
| `panel` | `x`, `y`, `w`, `h` |

Convenience helper surface:

| Method | Arguments |
|---|---|
| `add_button` | `text, x, y, w, h, onClick` |
| `add_label` | `text, x, y` |
| `add_checkbox` | `text, x, y, checked, onChange` |
| `add_slider` | `x, y, w, min, max, value, onChange` |
| `add_textbox` | `x, y, w, text, onChange` |
| `add_progress` | `x`, `y`, `w`, `value` |
| `add_dropdown` | `x`, `y`, `w`, `options`, `value`, `onChange` |
| `add_listbox` | `x`, `y`, `w`, `h`, `items`, `onChange` |
| `add_image` | `x`, `y`, `w`, `h`, `texture` |
| `add_icon_button` | `x`, `y`, `w`, `h`, `icon`, `onClick` |
| `add_toggle` | `text`, `x`, `y`, `checked`, `onChange` |
| `add_spinner` | `x`, `y`, `value`, `onChange` |
| `add_colorpicker` | `x`, `y`, `color`, `onChange` |
| `add_canvas` | `x`, `y`, `w`, `h` |
| `add_tabs` | `x`, `y`, `w`, `tabs` |
| `add_panel` | `x`, `y`, `w`, `h` |
| `add_tooltip` | `component, text` |

`menu.open()`, `menu.close()`, and `menu.destroy()` call the corresponding capability. Click handling is delivered as `menu_click` events; a component handler is registered automatically for the convenience methods.

### Confirmation prompt

```js
const result = await pjb.ui.prompt.confirm({
  message: "Allow this action?",
  remember_option: false,
  timeout_ms: 10000
});
// result: { accepted, remember, timed_out }
```

The client clamps prompt waits to 30 seconds. Test mode auto-accepts without a UI.

---

## Events and input

| Capability | `pjb` entry point | Allows |
|---|---|---|
| `event.subscriptions.on` | `pjb.call("event.subscriptions.on", {event})` | Subscribe to input/network events |
| `event.subscriptions.off` | `pjb.call("event.subscriptions.off", {event})` | Unsubscribe |
| `events.keydown` | `pjb.call("events.keydown", {key})` | Raw key-down delivery for a key |
| `events.keyup` | `pjb.call("events.keyup", {key})` | Raw key-up delivery for a key |
| `events.keybind` | `pjb.keybinds.register(...)` | Keybind press delivery (also requires `keybinds.register`) |
| `events.mouse.move` | `pjb.call("events.mouse.move", opts)` | Mouse movement delivery |
| `events.mouse.button` | `pjb.call("events.mouse.button", opts)` | Mouse button delivery |
| `events.network.custom_recv` | `pjb.call(...subscribe...)` | Receive custom server data |

Tick, frame, chat, command, and menu-click events are delivered to local `pjb.on` handlers without an input subscription. See [Events](events.md).

### Key events

```js
pjb.call("events.keydown", { key: "K" }); // requires events.keydown
pjb.call("events.keyup", { key: "K" });

pjb.on("keydown", payload => {
  // payload.key, payload.key_code
});
```

Keys use GLFW names such as `key.keyboard.k`, or a numeric key code. Unsubscribe:

```js
pjb.call("event.subscriptions.off", { event: "keydown", key: "K" });
```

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

---

## Keybinds

| Capability | `pjb` entry point | Allows |
|---|---|---|
| `keybinds.register` | `pjb.keybinds.register(bind, key, fn)` | Create a client keybind |
| `keybinds.unregister` | `pjb.keybinds.unregister(bind)` | Remove a client keybind |

```js
pjb.keybinds.register("ability", "key.keyboard.r", () => {
  pjb.chat.send("ability");
});
pjb.keybinds.unregister("ability");
```

---

## Chat and commands

| Capability | `pjb` entry point | Allows |
|---|---|---|
| `chat.send` | `pjb.chat.send(text)` | Send chat to the server |
| `chat.send.client` | `pjb.chat.sendClient(cmd)`, `pjb.command(cmd)` | Run a client-side command |

```js
pjb.chat.send("Hello server");        // chat.send
pjb.chat.sendClient("/help");         // chat.send.client
pjb.command("/help");                 // alias for chat.sendClient
```

`pjb.commands.register(name, fn)` receives `/pjb <name>` command payloads and uses `event.subscriptions.on` for the `command` channel.

```js
pjb.commands.register("greet", payload => {
  pjb.chat.send(`Hello ${payload.args.join(" ")}`);
});
```

`pjb.register_command` is an alias. `unregister` is currently a no-op; the handler remains until the script stops.

---

## Network

| Capability | `pjb` entry point | Allows |
|---|---|---|
| `network.custom.send` | `pjb.network.send(channel, payload)` | Send custom data to the server |

Incoming custom data additionally requires `events.network.custom_recv`.

```js
pjb.network.send("my_channel", { hello: true });
```

---

## Raycast, entities, particles, metrics

| Capability | `pjb` entry point | Allows |
|---|---|---|
| `raycast.cast` | `pjb.raycast(opts)` | Raycast from the camera/player |
| `entities.list` | `pjb.entities.list(opts)` | List nearby entities |
| `entities.query` | `pjb.entities.query(opts)` | Filter nearby entities |
| `particles.spawn` | `pjb.particles.spawn(opts)` | Spawn client particles |
| `metrics.get` | `pjb.metrics.get()` | Read FPS, ping, memory, entity/player counts |

```js
const hit = pjb.call("raycast.cast", { max_distance: 64 });
const ents = pjb.call("entities.list", { type: "player" });
pjb.particles.spawn({ particle: "minecraft:flame", count: 10 });
const stats = pjb.call("metrics.get");
```

Raycast returns `{ hit, type, x, y, z, block?, entity? }`. Entity results include position and block/entity details the client reports.

---

## Audio, microphone, streams, voice

| Capability | `pjb` entry point | Allows |
|---|---|---|
| `audio.play` | `pjb.audio.play(opts)` | Play a registered sound |
| `audio.stop` | `pjb.audio.stop(id)` | Stop client sound playback |
| `audio.stream.start` | `pjb.audioStream.start(opts)` | Start a PCM audio stream |
| `audio.stream.stop` | `pjb.audioStream.stop(id)` | Stop a stream |
| `audio.stream.set_volume` | `pjb.audioStream.setVolume(id, v)` | Change stream volume |
| `audio.stream.pause` | `pjb.audioStream.pause(id)` | Pause a stream |
| `audio.stream.resume` | `pjb.audioStream.resume(id)` | Resume a stream |
| `microphone.start` | `pjb.microphone.start(opts)` | Start microphone capture |
| `microphone.stop` | `pjb.microphone.stop(id)` | Stop capture |
| `microphone.set_mute` | `pjb.microphone.setMute(bool)` | Mute/unmute capture |
| `microphone.get_state` | `pjb.microphone.getState()` | Read capture state |
| `microphone.level.subscribe` | `pjb.microphone.level.subscribe(fn)` | Receive level events |
| `microphone.level.unsubscribe` | `pjb.microphone.level.unsubscribe(fn)` | Stop level events |
| `microphone.vad.set` | `pjb.microphone.vad.set(opts)` | Configure voice activity detection |
| `voice.subscribe` | `pjb.voice.subscribe(fn)` | Receive voice frames |
| `voice.unsubscribe` | `pjb.voice.unsubscribe(fn)` | Stop voice frames |

See [Audio & Voice](audio.md) for payloads and manual verification.

---

## Textures and animation

| Capability | `pjb` entry point | Allows |
|---|---|---|
| `texture.upload` | `pjb.texture.upload(opts)` | Upload a client texture |
| `texture.destroy` | `pjb.texture.destroy(handle)` | Destroy a texture |
| `texture.atlas.create` | `pjb.texture.atlas.create(opts)` | Create a texture atlas |
| `animate.start` | `pjb.animate.start(opts)` | Start an animation |
| `animate.stop` | `pjb.animate.stop(handle)` | Stop an animation |

```js
const tex = pjb.texture.upload({ handle: "status", image: base64Png });
pjb.texture.destroy("status");

const atlas = pjb.texture.atlas.create({
  handle: "icons",
  images: [
    { width: 16, height: 16, rgba: base64OrBytes }
  ]
});

const anim = pjb.animate.start({
  target: label.handle,
  property: "font_size",
  from: 9,
  to: 18,
  duration_ms: 500,
  easing: "linear",
  loop: false,
  pingpong: false
});

pjb.animate.stop(anim.animation_id);
```

---

## Client control

| Capability | `pjb` entry point | Allows |
|---|---|---|
| `client.pref.set` | `pjb.client.pref.set(key, value)` | Write a client preference |
| `client.pref.get` | `pjb.client.pref.get(key)` | Read a client preference |
| `script.control.start` | `pjb.script.control.start(name)` | Start another client script |
| `script.control.stop` | `pjb.script.control.stop(name)` | Stop another client script |
| `script.control.reload` | `pjb.script.control.reload(name)` | Reload another client script |

---

## Sandbox-only permissions

These operations are implemented by the sandbox host rather than the registry and are still permission-checked:

| Permission | Entry point |
|---|---|
| `logger.info`, `logger.warn`, `logger.error` | `pjb.log`, `pjb.logger(name).info/warn/error`, `console.*` |
| `player.<field>` | `pjb.Player().<field>` reads and getters |
| `player._rw.<field>` | `pjb.Player().<field> = value` and setters |
| `inventory.list`, `inventory.get` | `pjb.inventory().list/get` |
| `inventory.set`, `inventory.clear` | `pjb.inventory().set/clear` |
| `storage.get`, `storage.set` | `pjb.storage.get/set` |
| `storage.delete`, `storage.list` | `pjb.storage.delete/list` |
| `menu.create`, `menu.add_<type>` | `pjb.menu(...)` and `add_*` methods |
| `menu.add_tooltip`, `menu.open`, `menu.close` | Menu helper methods |
| `server.request` | `pjb.request(key)` |

---

## Permission failures

A call outside the active granted set is a hard failure. Scripts should catch and report it rather than assuming a no-op:

```js
try {
  pjb.draw_2d.rect({ x: 0.1, y: 0.1, x2: 0.5, y2: 0.5 });
} catch (err) {
  pjb.log(`rect denied: ${err.code}`);
}
```

The client checks the active set at call time; if the player has not granted a capability, subsequent calls fail even in an already-running script.
