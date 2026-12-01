---
title: Client Scripting
subtitle: JavaScript and WASM sandbox API
---

# Client Scripting

Client scripts are supplied by the server and run on the player's Fabric client
inside a sandbox. They are **not** Python scripts and do not share memory or
objects with server-side Python. All interaction is through the `pjb` API and
permission-checked capability calls.

## Script registration

Register a script from the server with
`client.scripts.register(name, source, auto_start=..., capabilities=..., metadata=...)`.

```python
from bridge.extensions.client_mod import client
client.scripts.register(
    "my-hud",
    source,
    auto_start=True,
    capabilities=["draw.2d.text", "draw.2d.update"],
    metadata={"format": "js"},
)
```

Metadata fields:

| Key | Meaning |
| --- | ------- |
| `format` | `"js"` (default) or `"wasm"` |
| `kind` | Accepted alias for `format` |
| `language` | Accepted alias for `format` |
| `capabilities` | Capability names required before the script may auto-start |

The server may also pass the WASM module as `wasm` or as a base64 `source` string
when `format`/`kind`/`language` is `"wasm"`. Re-registering the same name replaces
the script registration.

## Lifecycle

1. The server sends `SCRIPT_REGISTER`.
2. The client stores the source and metadata. If any metadata capability is not
   granted, an auto-start script remains pending.
3. When the capability set changes, pending scripts are started if all declared
   metadata capabilities are now granted.
4. Top-level JavaScript runs once, inside an async wrapper, so top-level `await`
   is allowed.
5. Registered handlers run until the script stops, is replaced, or the client
   disconnects.
6. Disconnect destroys the sandbox process and all script state.

Scripts can control other scripts through `pjb.script.control` (requires the
matching `script.control.*` capability):

```js
pjb.script.control.start("my-hud");
pjb.script.control.stop("my-hud");
pjb.script.control.reload("my-hud");
```

## Declaring permissions

Declare every capability the script uses:

```js
pjb.capabilities([
  "draw.2d.text",
  "draw.2d.update",
  "logger.info",
]);
```

`pjb.declare(...)` is an alias. Declaration does not grant permission by itself;
the server/client permission flow must also grant the names. A call whose
capability is missing throws an error with `code: "PERMISSION_DENIED"` (or the
capability registry's error code).

## IDE completions

The server creates `plugins/PyJavaBridge/scripts/client/` on first start with:

- `pjb.d.ts` — declarations for the full client `pjb` API
- `jsconfig.json` — JavaScript checking and inclusion of `pjb.d.ts`

Put client scripts in that directory and add `// @ts-check` at the top. VS Code
will provide member/signature completions without any extension. Existing files
are never overwritten.

## Developer mode and logging

The client uses two diagnostic channels:

- **Console/log:** verbose internals for client debugging — packet bodies, capability
  arguments/results, permission sets, sandbox process lifecycle, stdout/stderr,
  stack traces, and script metadata. These logs are always available in the
  Minecraft log.
- **Chat:** concise messages for script authors — script waiting/started/stopped,
  permission requests, declared capabilities, and actionable capability failures
  with hints such as the exact missing `player._rw.pos` permission.

Chat diagnostics require developer mode in `config/pjb_client.json`:

```json
{"developer_mode": true}
```

The file is created with `developer_mode: false` on first launch. Chat diagnostics
are off by default; functional permission prompts remain visible regardless.

## Console and logging

`console.log/info/warn/error` and `pjb.log(...)` are routed through the client
logger capability. `pjb.logger(name)` returns a named logger:

```js
const log = pjb.logger("MyAddon");
log.info("started");
log.warn("low health");
log.error("failed");
```

Logger operations require the corresponding `logger.info`, `logger.warn`, or
`logger.error` permission. Keep successful-run logging concise.

## Core API

### `pjb.call(op, args)`

Raw capability call. Use this for operations that do not have a convenience
wrapper, including event subscriptions:

```js
pjb.call("events.keydown", { key: "K" });
pjb.call("event.subscriptions.off", { event: "mouse_move" });
```

It returns the capability result or throws an `Error` with `code`, `message`, and
optional `value`.

### `pjb.capabilities(list)` / `pjb.declare(list)`

Declare required capability names. See [Capabilities](capabilities.md).

### `pjb.request(key)`

Ask the server for a value registered as request data. The Python side registers
it with `await client.request_data.set(key, value)`. The returned value is the
server's response.

### `pjb.now()`

Milliseconds from the client's monotonic timer.

### Timers

```js
const id = pjb.setTimeout(() => pjb.log("later"), 500);
pjb.clearTimeout(id);

const repeat = pjb.setInterval(() => pjb.log("tick"), 1000);
pjb.clearInterval(repeat);
```

Timers advance on client ticks. A handler that throws is caught and logged; it
does not stop other handlers.

### Events

```js
pjb.on("tick", payload => { /* ... */ });
pjb.off("tick", handler);
pjb.emit("custom-local-event", value);
pjb.events === pjb; // alias
```

`pjb.on` registers a **local** JavaScript handler. Tick/frame/chat/command/menu
events are delivered automatically. Input and custom network events additionally
need their subscription capability; see [Events](events.md).

### Raw network

```js
pjb.network.send("my_channel", { hello: true });
pjb.network.custom.send("my_channel", { hello: true });
```

Sends custom data to the server and requires `network.custom.send`. Receiving
requires `events.network.custom_recv` and a subscription.

## Chat and commands

```js
pjb.chat.send("Hello server");        // chat.send
pjb.chat.sendClient("/help");         // chat.send.client (client-side command)
pjb.command("/help");                 // alias for chat.sendClient
```

`pjb.send(...)` is the chat-send function. It is not the raw capability call; use
`pjb.call` for that.

Register a handler for `/pjb <name> ...`:

```js
pjb.commands.register("greet", payload => {
  pjb.chat.send(`Hello ${payload.args.join(" ")}`);
});
```

`pjb.register_command` is an alias. `unregister` is currently a no-op; the
handler remains until the script stops.

## Keybinds and input

```js
pjb.keybinds.register("ability", "key.keyboard.r", () => {
  pjb.chat.send("ability");
});
pjb.keybinds.unregister("ability");
```

Use `pjb.call("events.keydown", { key: "K" })` / `keyup` for raw key state, and
`pjb.call("events.mouse.move", { subscribe: true, throttle_ms: 50 })` /
`events.mouse.button` for mouse state. These require the corresponding event
capability and permission.

## Player and client preferences

```js
const me = pjb.Player();
me.pos;           // {x, y, z}
me.health;
me.name;
me.setYaw(90);

await pjb.client.pref.set("hud.scale", 1.25);
const scale = await pjb.client.pref.get("hud.scale");
```

Player fields are separate permissions: reads need `player.<field>` and writes
need `player._rw.<field>`. Request both the read and write permission your script
uses, for example:

```js
pjb.capabilities(["player.pos", "player._rw.pos"]);
```

Preference access requires `client.pref.get` or `client.pref.set`.

## Inventory and storage

```js
const inv = pjb.inventory();
const items = await inv.list();
const slot3 = await inv.get(3);
await inv.set(3, item);
await inv.clear();
```

Inventory access requires `inventory.list/get/set/clear`. `pjb.storage` is a
per-client key/value store:

```js
await pjb.storage.set("theme", "dark");
const theme = await pjb.storage.get("theme");
await pjb.storage.delete("theme");
const keys = await pjb.storage.list();
```

Storage requires `storage.set/get/delete/list`.

## Resources

Server scripts can register resources; client scripts fetch them by name:

```js
const resource = await pjb.resources.fetch("config.json");
// { name, hash, content_type, data } where data is base64
```

`resources.fetch` is a permission. Resources are synchronized with the script
manifest and cached per server.

## Drawing, UI, audio, voice, and other services

These have dedicated pages:

- [UI & Rendering](ui.md) — `draw_2d`, `draw_3d`, menus, HUD, texture, animate
- [Events](events.md) — all event names and payloads
- [Audio & Voice](audio.md) — sounds, streams, microphone, voice
- [Capabilities](capabilities.md) — every `pjb` method's capability name

## Error handling

The client rejects blank, unknown, and unregistered capability calls with a
structured error; the server-side Python API also validates names before sending.
Capability failures throw JavaScript `Error` objects:

```js
try {
  pjb.draw_2d.text({ text: "hello" });
} catch (err) {
  pjb.log(`${err.code}: ${err.message}`);
}
```

Common codes include `PERMISSION_DENIED`, `INVALID_KEY`, `INVALID_BIND`,
`WORLD_UNAVAILABLE`, `CAMERA_UNAVAILABLE`, `HANDLE_NOT_FOUND`, and service-specific
validation codes. Event and timer handler exceptions are caught and logged so
one failing callback does not stop the script.

## WASM

WASM modules are registered as base64 or binary `wasm` with format `wasm`. The
host provides a WebAssembly memory and a controlled `pjb` import surface; modules
must not assume Node.js, filesystem, network, or browser APIs. Use WASM for
self-contained computation and call back through the exposed host imports rather
than trying to import arbitrary native modules.

## Minimal complete example

```js
pjb.capabilities(["draw.2d.text", "draw.2d.update", "logger.info"]);

const log = pjb.logger("HUD");
const text = pjb.draw_2d.text({
  text: "Frame: 0",
  pos: [0.5, 0.1],
  font_size: 32,
  color: "#ffffffff"
});

let frame = 0;
pjb.on("tick", () => {
  frame++;
  text.update({ text: `Frame: ${frame}` });
  log.info(`frame=${frame}`);
});
```
