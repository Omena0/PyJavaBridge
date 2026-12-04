---
title: Capabilities — World
subtitle: raycast.cast, entities.*, particles.spawn, metrics.get reference
---

# Capabilities — World

| Capability | `pjb` entry point | Allows |
|---|---|---|
| `raycast.cast` | `pjb.call("raycast.cast", opts)` | Raycast from the camera/player |
| `entities.list` | `pjb.call("entities.list", opts)` | List nearby entities |
| `entities.query` | `pjb.call("entities.query", opts)` | Filter nearby entities |
| `particles.spawn` | `pjb.particles.spawn(opts)` | Spawn client particles |
| `metrics.get` | `pjb.metrics.get()` | Read FPS, ping, memory, entity/player counts |

```js
const hit = pjb.call("raycast.cast", { max_distance: 64 });
const ents = pjb.call("entities.list", { type: "player" });
pjb.particles.spawn({ particle: "minecraft:flame", count: 10 });
const stats = pjb.call("metrics.get");
```

Raycast returns `{ hit, type, x, y, z, block?, entity? }`. Entity results include position and block/entity details the client reports.
