---
title: Capabilities — UI
subtitle: ui.*, menu.*, and capability reference
---

# Capabilities — UI

| Capability | `pjb` entry point | Allows |
|---|---|---|
| `ui.create` | `pjb.ui.create(opts)`, `pjb.menu(...)` | Create a client menu and add components |
| `ui.open` | `pjb.ui.open(handle)`, `menu.open()` | Open a menu |
| `ui.close` | `pjb.ui.close(handle)`, `menu.close()` | Close a menu |
| `ui.destroy` | `pjb.ui.destroy(handle)` | Destroy a menu and its components |
| `ui.prompt.confirm` | `pjb.ui.prompt.confirm(opts)` | Show a modal confirmation prompt |

```js
const ui = pjb.ui.create({
  title: "My Menu",
  width: 0.6,
  height: 0.5,
  modal: true,
  components: [
    { id: "title", type: "label", text: "Settings", x: 0.05, y: 0.05 },
    { id: "apply", type: "button", text: "Apply", x: 0.05, y: 0.8, w: 0.25, h: 0.08 },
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

Convenience component types: `label`, `button`, `checkbox`, `slider`, `textbox`, `progress`, `dropdown`, `listbox`, `image`, `iconbutton`, `toggle`, `spinner`, `colorpicker`, `canvas`, `tabs`, `panel`.
