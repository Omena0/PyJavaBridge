---
title: Client UI & Rendering
subtitle: 2D/3D drawing, menus, textures, animation reference
---

# Client UI & Rendering

All rendering is client-local and requires permissions. 2D coordinates are normalized to the current scaled window (`0.0`–`1.0`); 3D coordinates are world coordinates. Colors accept ARGB integers or `#RRGGBB` / `#AARRGGBB` strings. Numeric strings are coerced where the capability accepts a number.

See [Capabilities](capabilities.md) for the full capability/entry-point mapping.

---

## 2D drawing

Create a primitive with `pjb.draw_2d` (alias `pjb.draw2d`):

```js
const line = pjb.draw_2d.line({
  x: 0.1, y: 0.1, x2: 0.9, y2: 0.1,
  width: 2, color: "#ff00ff00"
});

const rect = pjb.draw_2d.rect({
  x: 0.2, y: 0.2, x2: 0.6, y2: 0.5,
  width: 2, corner_radius: 0.01, color: 0xffff8800
});

const circle = pjb.draw_2d.circle({
  x: 0.5, y: 0.5, radius: 0.1, color: "0xff0000"
});
```

| Capability | Fields | Defaults |
|---|---|---|
| `draw.2d.line` | `x`, `y`, `x2`, `y2`, `width`, `color`, optional `handle` | width 1, color white |
| `draw.2d.rect` | `x`, `y`, `x2`, `y2`, `width`, `corner_radius`, `color` | width 0, radius 0, white |
| `draw.2d.circle` | `x`, `y`, `radius`, `color` | white |

The returned result includes a `handle`. Remove explicitly:

```js
pjb.draw_2d.remove(line);
pjb.draw_2d.remove(rect.handle);
```

Handles are strings. Passing a handle object is accepted by the JavaScript helpers. Reusing a handle replaces that primitive.

### Text and HUD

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

| Field | Meaning |
|---|---|
| `text` | Display text |
| `pos` | `[x, y]` or `{x, y}`; alternatively `x`/`y` |
| `font_size` | Font units; minimum 1, default 9 |
| `color` | ARGB/string color |
| `handle` | Reuse an existing handle |

`update` preserves omitted fields. `width`/`height` are returned in normalized window units when the window/text renderer is available.

`pjb.hud.text/update/remove` are compatibility aliases for the same 2D text operations.

### 2D images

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

`image` may be an existing texture identifier, a base64 PNG, or raw image bytes. The client registers dynamic textures under `pjb:`. `width`/`height` default to 64 and are clamped to at least 1.

---

## 3D drawing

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

---

## Menus

Create a client menu with `pjb.menu(title, width, height, modal)` and add components. Positions and sizes are normalized.

> **Early-alpha limitation:** the convenience `add_*` helpers currently forward to `ui.create` without attaching the component to the already-created menu. They do not yet produce a working component in the original menu. Use `pjb.ui.create({ components: [...] })` below for a working menu, or expect the helper signatures to change. `pjb.menu(...)`, `open`, `close`, and `destroy` themselves are valid capability calls.

```js
const menu = pjb.menu("My Menu", 0.6, 0.5, true);

const title = menu.add_label("Settings", 0.05, 0.05);
const button = menu.add_button("Apply", 0.05, 0.8, 0.25, 0.08, payload => {
  pjb.chat.send("apply");
});

const slider = menu.add_slider(0.4, 0.3, 0.5, 0, 100, 50, payload => {
  pjb.log(`slider=${payload.value}`);
});

menu.open();
menu.close();
```

Working menu construction:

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

`ui.create` result fields: `handle` for the menu and `components` mapping each descriptor `id` (or generated component handle) to its component handle. Component types and fields follow the table below.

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

Convenience helper surface (see limitation above):

| Method | Arguments |
|---|---|
| `add_button` | `text, x, y, w, h, onClick` |
| `add_label` | `text, x, y` |
| `add_checkbox` | `text, x, y, checked, onChange` |
| `add_slider` | `x, y, w, min, max, value, onChange` |
| `add_textbox` | `x, y, w, text, onChange` |
| `add_progress` | `x, y, w, value` |
| `add_dropdown` | `x, y, w, options, value, onChange` |
| `add_listbox` | `x, y, w, h, items, onChange` |
| `add_image` | `x, y, w, h, texture` |
| `add_icon_button` | `x, y, w, h, icon, onClick` |
| `add_toggle` | `text, x, y, checked, onChange` |
| `add_spinner` | `x, y, value, onChange` |
| `add_colorpicker` | `x, y, color, onChange` |
| `add_canvas` | `x, y, w, h` |
| `add_tabs` | `x, y, w, tabs` |
| `add_panel` | `x, y, w, h` |
| `add_tooltip` | `component, text` |

The lower-level `pjb.ui.create({ title, width, height, modal, components })` accepts component descriptors with `type`, `x`, `y`, `w`, `h`, and type-specific fields. Supported types include `button`, `label`, `checkbox`, `slider`, `textbox`, `progress`, `dropdown`, `listbox`, `image`, `iconbutton`, `toggle`, `spinner`, `colorpicker`, `canvas`, `tabs`, and `panel`.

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

## Textures

```js
const tex = pjb.texture.upload({ handle: "status", image: base64Png });
pjb.texture.destroy("status");

const atlas = pjb.texture.atlas.create({
  handle: "icons",
  images: [
    { width: 16, height: 16, rgba: base64OrBytes }
  ]
});
```

Texture input follows the image rules above. Atlas creation requires explicit raw image maps with width/height/rgba. Destroying a texture also invalidates draw components that used it.

---

## Animation

```js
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

| Field | Default | Meaning |
|---|---|---|
| `target` | required | Component handle to animate |
| `property` | required | Numeric property name (e.g. `font_size`) |
| `from` | current value | Starting value |
| `to` | required | Ending value |
| `duration_ms` | 0 | Animation duration in milliseconds |
| `easing` | `"linear"` | Easing curve |
| `loop` | false | Repeat when complete |
| `pingpong` | false | Reverse direction on repeat |

`from` defaults to the current numeric property value. `duration` is an accepted alias for `duration_ms`; `id` is an alias for `animation_id` on stop.

---

## Cleanup rules

- A script that is stopped or replaced loses its sandbox state.
- Disconnecting destroys menus, draw state, textures, animations, and pending requests.
- Removing a component is explicit; recreating with the same handle replaces the stored primitive.
- Invalid/missing handles return `HANDLE_NOT_FOUND` (or `HANDLE_REQUIRED` when a handle is mandatory).
