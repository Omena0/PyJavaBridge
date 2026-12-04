---
title: Client Overview
subtitle: PJBClient scripting concepts, permissions, and lifecycle
---

# Client Overview

Client scripts are server-provided programs that run on a player's machine inside the PJBClient Fabric mod. They extend the server into the client: UI, input, audio, drawing, and other client-local features execute close to the player, without requiring a custom client mod per server.

A client script is **not** a Python server script moved across the network. It is JavaScript (or WebAssembly) running in a sandboxed host process on the client, with a deliberately limited capability surface. Every operation the script performs requires a capability granted by the player to that specific server.

---

## Architecture

```
Server (Python)  <───TCP proto-v2───>  Client (PJBClient Fabric mod)
   │                                          │
   ├─ register scripts                        ├─ sandbox host (SES)
   ├─ request capabilities                    ├─ capability registry
   ├─ send commands/capabilities              ├─ JS/WASM script engine
   └─ draw/UI/audio/voice                     └─ Minecraft client APIs
```

The server and client communicate over a dedicated TCP connection (proto-v2, separate from the Minecraft game connection). The server owns the script registry and capability requests; the client owns execution, rendering, input, and audio.

---

## A script is just a file

Server scripts register client scripts with `client.scripts.register(name, source, auto_start=..., capabilities=..., metadata=...)`. The server sends the source hash and, on demand, the full source. The client caches scripts per server address and only re-downloads when the hash changes.

```python
from bridge.client_mod import client

client.scripts.register(
    "hud.js",
    open("hud.js").read(),
    auto_start=True,
    capabilities=["draw.2d.text", "draw.2d.update", "logger.info"],
    metadata={"format": "js"},
)
```

Once registered, the script is delivered to every client that joins. Auto-start begins after the script's declared capabilities are granted.

---

## Capabilities and permissions

Permissions are **grants made by the player to a particular server**. The server requests capabilities; the player sees a consent prompt and accepts or denies. A script can declare which capabilities it needs, but declaration alone does not grant them.

```python
from bridge.client_mod import client

session = client.session(player)
await session.permissions.request(
    ["draw.2d.text", "draw.2d.update", "logger.info"],
    reason="Draw a scoreboard HUD",
    remember=True,
    timeout=60.0,
)
```

Capability names follow a `domain.verb` or `domain.noun.verb` pattern (for example `draw.2d.text`, `microphone.start`, `audio.stream.start`). The server should request only what it needs. The client checks every call against the active grant set; calls without a granted capability fail.

See [Capabilities](capabilities/index.md) for the complete capability reference.

---

## Lifecycle

1. **Register** — Server calls `client.scripts.register(...)`. Source is sent with the next `SCRIPT_MANIFEST`.
2. **Deliver** — Client receives the manifest. If the local hash matches, it loads the cached copy; otherwise it requests the source.
3. **Start** — If `auto_start` is true and all metadata capabilities are granted, the script runs immediately. Otherwise it waits until capabilities are granted.
4. **Execute** — Top-level JavaScript runs once inside an async wrapper (top-level `await` works). Handlers registered with `pjb.on(...)` persist until the script stops.
5. **Stop** — `pjb.script.control.stop(name)` ends execution but preserves registration.
6. **Unregister** — Removes the script registration entirely.

Client scripts persist across reconnects until explicitly unregistered. Server-side Python scripts and client scripts have independent lifetimes.

---

## The `pjb` API

All client-side functionality is exposed through the global `pjb` object:

```js
pjb.capabilities(["draw.2d.text", "logger.info"]);
pjb.log("hello");
pjb.on("tick", () => { /* ... */ });
```

The full surface:

| Area | Entry point | Page |
|---|---|---|
| Core (timers, events, logging, requests) | `pjb.*` | [Scripting](scripting/index.md) |
| Capability declarations | `pjb.capabilities()` | [Capabilities](capabilities/index.md) |
| 2D drawing | `pjb.draw_2d.*` | [Drawing — 2D](drawing/2d.md) |
| 3D drawing | `pjb.draw_3d.*` | [Drawing — 3D](drawing/3d.md) |
| Menus and UI | `pjb.menu(...)`, `pjb.ui.create()` | [UI — Menus](ui/menus.md) |
| Confirmation prompts | `pjb.ui.prompt.confirm()` | [UI — Prompts](ui/prompts.md) |
| Events (tick, chat, input, network) | `pjb.on()`, `pjb.call()` | [Events](events/index.md) |
| Sound playback | `pjb.audio.play()` | [Audio & Microphone](audio-microphone/index.md) |
| PCM streams | `pjb.audioStream.*` | [Audio & Microphone](audio-microphone/index.md) |
| Microphone | `pjb.microphone.*` | [Audio & Microphone](audio-microphone/index.md) |
| Voice | `pjb.voice.subscribe()` | [Audio & Microphone](audio-microphone/index.md) |
| Entities | `pjb.call("entities.list", ...)` | [Scripting](scripting/index.md) |
| Particles | `pjb.particles.spawn()` | [Scripting](scripting/index.md) |
| Raycast | `pjb.raycast()` | [Scripting](scripting/index.md) |
| Metrics | `pjb.metrics.get()` | [Scripting](scripting/index.md) |
| Keybinds | `pjb.keybinds.register()` | [Scripting](scripting/index.md) |
| Chat/commands | `pjb.chat.*`, `pjb.commands.register()` | [Scripting](scripting/index.md) |
| Preferences | `pjb.client.pref.*` | [Scripting](scripting/index.md) |
| Storage | `pjb.storage.*` | [Scripting](scripting/index.md) |
| Inventory | `pjb.inventory.*` | [Scripting](scripting/index.md) |
| Textures | `pjb.texture.*` | [Scripting](scripting/index.md) |
| Animation | `pjb.animate.*` | [Scripting](scripting/index.md) |
| Custom network data | `pjb.network.send()` | [Scripting](scripting/index.md) |
| Script control | `pjb.script.control.*` | [Scripting](scripting/index.md) |
| WASM | format `"wasm"` | [Scripting](scripting/index.md) |
| Errors | `err.code`, `err.message` | [Scripting](scripting/index.md) |
| Protocol & security | proto-v2 frames, handshake | [Protocol](protocol/index.md) |

---

## Getting started

The server creates `plugins/PyJavaBridge/scripts/client/` on first start with:

- `pjb.d.ts` — TypeScript declarations for the full client `pjb` API
- `jsconfig.json` — JavaScript checking

Put client scripts in that directory and add `// @ts-check` at the top:

```js
// @ts-check
pjb.capabilities(["draw.2d.text", "logger.info"]);
pjb.log("script loaded");
```

VS Code will provide member and signature completions without any extension. Existing files are never overwritten.
