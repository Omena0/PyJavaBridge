---
title: Capabilities — Drawing
subtitle: draw.2d and draw.3d capability reference
---

# Capabilities — Drawing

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

```js
const line = pjb.draw_2d.line({
  x: 0.1, y: 0.1, x2: 0.9, y2: 0.1,
  width: 2, color: "#ff00ff00"
});

const rect = pjb.draw_2d.rect({
  x: 0.2, y: 0.2, x2: 0.6, y2: 0.5,
  width: 2, corner_radius: 0.01, color: 0xffff8800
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

`pjb.hud.text/update/remove` are compatibility aliases for the same 2D text operations.
