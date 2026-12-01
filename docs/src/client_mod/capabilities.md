---
title: Client Capabilities
subtitle: Permission names and API mapping
---

# Client Capabilities

Every client operation is permission-checked. The table below lists the 63
capabilities registered by the client mod, their JavaScript entry points, and
what they allow. Capabilities are managed per player/session through the server
request/prompt flow; they are never global.

> A script must include each capability it uses in `metadata.capabilities` and/or
> `pjb.capabilities([...])`. Calls without a granted permission throw an error.

## Drawing

| Capability | `pjb` entry point | Allows |
| --- | --- | --- |
| `draw.2d.line` | `pjb.draw_2d.line(opts)` | Create/update a 2D line by handle |
| `draw.2d.rect` | `pjb.draw_2d.rect(opts)` | Create/update a 2D rectangle |
| `draw.2d.circle` | `pjb.draw_2d.circle(opts)` | Create/update a 2D circle |
| `draw.2d.text` | `pjb.draw_2d.text(opts)` | Create a text/HUD component |
| `draw.2d.update` | `handle.update(opts)` | Update an existing 2D component |
| `draw.2d.remove` | `handle.remove()` / `pjb.draw_2d.remove` | Remove a 2D component |
| `draw.2d.image.show` | `pjb.draw_2d.image.show(opts)` | Show a 2D image |
| `draw.2d.image.update` | `pjb.draw_2d.image.update(handle, opts)` | Update a 2D image |
| `draw.2d.image.remove` | `pjb.draw_2d.image.remove(handle)` | Remove a 2D image |
| `draw.3d.line` | `pjb.draw_3d.line(opts)` | Create a 3D line |
| `draw.3d.rect` | `pjb.draw_3d.rect(opts)` | Create a 3D rectangle |
| `draw.3d.ball` | `pjb.draw_3d.ball(opts)` | Create a 3D ball/sphere |
| `draw.3d.text` | `pjb.draw_3d.text(opts)` | Create 3D text |
| `draw.3d.image` | `pjb.draw_3d.image(opts)` | Create a 3D image |

See [UI & Rendering](ui.md) for option fields and handle behavior.

## Menus and UI

| Capability | `pjb` entry point | Allows |
| --- | --- | --- |
| `ui.create` | `pjb.ui.create(opts)`, `pjb.menu(...)` | Create a client menu and add components |
| `ui.open` | `pjb.ui.open(handle)`, `menu.open()` | Open a menu |
| `ui.close` | `pjb.ui.close(handle)`, `menu.close()` | Close a menu |
| `ui.destroy` | `pjb.ui.destroy(handle)` | Destroy a menu and its components |
| `ui.prompt.confirm` | `pjb.ui.prompt.confirm(opts)` | Show a modal confirmation prompt |

Convenience menu operations have granular sandbox permissions:
`menu.add_<type>`, `menu.add_tooltip`, `menu.open`, and `menu.close`. Granting
`ui.create` also permits component creation through the convenience wrapper.

## Events and input

| Capability | `pjb` entry point | Allows |
| --- | --- | --- |
| `event.subscriptions.on` | `pjb.call("event.subscriptions.on", {event})` | Subscribe to input/network events |
| `event.subscriptions.off` | `pjb.call("event.subscriptions.off", {event})` | Unsubscribe |
| `events.keydown` | `pjb.call("events.keydown", {key})` | Raw key-down delivery for a key |
| `events.keyup` | `pjb.call("events.keyup", {key})` | Raw key-up delivery for a key |
| `events.keybind` | `pjb.keybinds.register(...)` | Keybind press delivery (also requires `keybinds.register`) |
| `events.mouse.move` | `pjb.call("events.mouse.move", opts)` | Mouse movement delivery |
| `events.mouse.button` | `pjb.call("events.mouse.button", opts)` | Mouse button delivery |
| `events.network.custom_recv` | `pjb.call(...subscribe...)` | Receive custom server data |

Tick, frame, chat, command, and menu-click events are delivered to local
`pjb.on` handlers without an input subscription. See [Events](events.md).

## Keybinds

| Capability | `pjb` entry point | Allows |
| --- | --- | --- |
| `keybinds.register` | `pjb.keybinds.register(bind, key, fn)` | Create a client keybind |
| `keybinds.unregister` | `pjb.keybinds.unregister(bind)` | Remove a client keybind |

## Chat and commands

| Capability | `pjb` entry point | Allows |
| --- | --- | --- |
| `chat.send` | `pjb.chat.send(text)` | Send chat to the server |
| `chat.send.client` | `pjb.chat.sendClient(cmd)`, `pjb.command(cmd)` | Run a client-side command |

`pjb.commands.register(name, fn)` receives `/pjb <name>` command payloads and
uses `event.subscriptions.on` for the `command` channel.

## Network

| Capability | `pjb` entry point | Allows |
| --- | --- | --- |
| `network.custom.send` | `pjb.network.send(channel, payload)` | Send custom data to the server |

Incoming custom data additionally requires `events.network.custom_recv`.

## Raycast, entities, particles, metrics

| Capability | `pjb` entry point | Allows |
| --- | --- | --- |
| `raycast.cast` | `pjb.raycast(opts)` | Raycast from the camera/player |
| `entities.list` | `pjb.entities.list(opts)` | List nearby entities |
| `entities.query` | `pjb.entities.query(opts)` | Filter nearby entities |
| `particles.spawn` | `pjb.particles.spawn(opts)` | Spawn client particles |
| `metrics.get` | `pjb.metrics.get()` | Read FPS, ping, memory, entity/player counts |

## Audio, microphone, streams, voice

| Capability | `pjb` entry point | Allows |
| --- | --- | --- |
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

## Textures and animation

| Capability | `pjb` entry point | Allows |
| --- | --- | --- |
| `texture.upload` | `pjb.texture.upload(opts)` | Upload a client texture |
| `texture.destroy` | `pjb.texture.destroy(handle)` | Destroy a texture |
| `texture.atlas.create` | `pjb.texture.atlas.create(opts)` | Create a texture atlas |
| `animate.start` | `pjb.animate.start(opts)` | Start an animation |
| `animate.stop` | `pjb.animate.stop(handle)` | Stop an animation |

## Client control

| Capability | `pjb` entry point | Allows |
| --- | --- | --- |
| `client.pref.set` | `pjb.client.pref.set(key, value)` | Write a client preference |
| `client.pref.get` | `pjb.client.pref.get(key)` | Read a client preference |
| `script.control.start` | `pjb.script.control.start(name)` | Start another client script |
| `script.control.stop` | `pjb.script.control.stop(name)` | Stop another client script |
| `script.control.reload` | `pjb.script.control.reload(name)` | Reload another client script |

## Sandbox-only permissions

These operations are implemented by the sandbox host rather than the registry and
are still permission-checked:

| Permission | Entry point |
| --- | --- |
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

## Permission failures

A call outside the active granted set is a hard failure. Scripts should catch and
report it rather than assuming a no-op:

```js
try {
  pjb.draw_2d.rect({ x: 0.1, y: 0.1, x2: 0.5, y2: 0.5 });
} catch (err) {
  pjb.log(`rect denied: ${err.code}`);
}
```

The client checks the active set at call time; after the server revokes a
capability, subsequent calls fail even in an already-running script.
