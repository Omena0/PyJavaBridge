---
title: Drawing — UI Menus
subtitle: Client menus, components, and layout
---

# UI — Menus

Create client menus with `pjb.menu(title, width, height, modal)` and add components. Positions and sizes are normalized (`0.0`–`1.0`).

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

pjb.ui.close(ui.handle);
pjb.ui.destroy(ui.handle);
```

`ui.create` result fields: `handle` for the menu and `components` mapping each descriptor `id` to its component handle.

Component types: `label`, `button`, `checkbox`, `slider`, `textbox`, `progress`, `dropdown`, `listbox`, `image`, `iconbutton`, `toggle`, `spinner`, `colorpicker`, `canvas`, `tabs`, `panel`.

`menu.open()`, `menu.close()`, and `menu.destroy()` call the corresponding capability. Click handling is delivered as `menu_click` events.
