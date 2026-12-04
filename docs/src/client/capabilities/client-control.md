---
title: Capabilities — Client Control
subtitle: client.pref.*, script.control.*, storage.*, inventory.*, pjb.network.send() reference
---

# Capabilities — Client Control

| Capability | `pjb` entry point | Allows |
|---|---|---|
| `client.pref.set` | `pjb.client.pref.set(key, value)` | Write a client preference |
| `client.pref.get` | `pjb.client.pref.get(key)` | Read a client preference |
| `script.control.start` | `pjb.script.control.start(name)` | Start another client script |
| `script.control.stop` | `pjb.script.control.stop(name)` | Stop another client script |
| `script.control.reload` | `pjb.script.control.reload(name)` | Reload another client script |
| `network.custom.send` | `pjb.network.send(channel, payload)` | Send custom data to the server |
| `storage.get` | `pjb.storage.get(key)` | Read a client preference |
| `storage.set` | `pjb.storage.set(key, value)` | Write a client preference |
| `storage.delete` | `pjb.storage.delete(key)` | Delete a client preference |
| `storage.list` | `pjb.storage.list()` | List client preferences |
| `inventory.list` | `pjb.inventory().list()` | List inventory items |
| `inventory.get` | `pjb.inventory().get(slot)` | Get an inventory slot |
| `inventory.set` | `pjb.inventory().set(slot, item)` | Set an inventory slot |
| `inventory.clear` | `pjb.inventory().clear()` | Clear inventory |
| `texture.upload` | `pjb.texture.upload(opts)` | Upload a client texture |
| `texture.destroy` | `pjb.texture.destroy(handle)` | Destroy a texture |
| `animate.start` | `pjb.animate.start(opts)` | Start an animation |
| `animate.stop` | `pjb.animate.stop(handle)` | Stop an animation |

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
