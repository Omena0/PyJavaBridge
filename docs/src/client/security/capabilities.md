---
title: Capability reference
subtitle: The permission-checked operations exposed by the client host
---

# Capability reference

A capability is a named operation that PJBClient exposes to scripts and, where
appropriate, to server-side Python. Capability names are stable API
identifiers. The host resolves the name, validates arguments, checks the
player's grant, and performs the operation.

The client host is the security boundary. Operations are dispatched through
an explicit capability registry or through dedicated sandbox host handlers
for script storage, player state, inventory, menus, logging, and request data.
Both paths must enforce the same player grant before performing the operation.
A wrapper function is a convenience layer; it must not bypass that check.

## Calling a capability

JavaScript uses the generic call interface:

~~~javascript
pjb.capabilities(["raycast.cast"]);

const hit = pjb.call("raycast.cast", {
    max_distance: 32,
    include_fluids: false
});
~~~

Python uses a typed method when one exists, or the session's generic call
method:

~~~python
session = client.session(player)

hit = await session.world.raycast(max_distance=32)
raw = await session.call("raycast.cast", {"max_distance": 32})
~~~

Both paths must enforce the same permission. A convenience wrapper must not
change the meaning of the underlying capability.

## Capability groups

The following groups describe the target API organization. The exact grant
names are listed in each subsection. A capability name is not a wildcard:
granting one operation must not grant an unrelated operation merely because
their names share a prefix.

### Script and diagnostics

| Capability | Purpose |
| --- | --- |
| `script.run` | Allow server-provided scripts to execute |
| `script.control.start` | Start another registered client script |
| `script.control.stop` | Stop another registered client script |
| `script.control.reload` | Restart another registered client script |
| `logger.info` | Write informational diagnostics |
| `logger.warn` | Write warning diagnostics |
| `logger.error` | Write error diagnostics |

Running a server-provided script requires `script.run` in addition to the
capabilities listed by that script. Script control is a separate permission
because starting or stopping another program changes the behavior of that
program.

### Client events and input

| Capability | Purpose |
| --- | --- |
| `events.keydown` | Observe configured key-down events |
| `events.keyup` | Observe configured key-up events |
| `events.keybind` | Receive registered PJB keybind activations |
| `events.mouse.move` | Subscribe to mouse movement |
| `events.mouse.button` | Observe configured mouse-button events |
| `events.network.custom_recv` | Receive custom server messages |
| `event.subscriptions.on` | Create a supported event subscription |
| `event.subscriptions.off` | Remove a supported event subscription |
| `keybinds.register` | Register a named client keybind |
| `keybinds.unregister` | Remove a named client keybind |

Input permissions should explain exactly what is observed. A script that
requires a particular key should not ask for unrestricted input access when a
narrow subscription can satisfy the feature.

### World and player information

| Capability | Purpose |
| --- | --- |
| `raycast.cast` | Read the block or entity hit by a client-side raycast |
| `entities.list` | List nearby client-side entities |
| `entities.query` | Query client-side entities using filters |
| `metrics.get` | Read supported client performance metrics |
| `player.<field>` | Read a specific exposed player field |
| `player._rw.<field>` | Change a specific exposed player field |

Player fields use explicit field-level permissions. Reading a player's
position is not the same grant as changing the player's position. A script
must not infer access to every player field from a single broad
`player.*` string.

Inventory access is separately permissioned:

| Capability | Purpose |
| --- | --- |
| `inventory.list` | List visible inventory contents |
| `inventory.get` | Read one inventory slot |
| `inventory.set` | Change a slot through a supported host operation |
| `inventory.clear` | Clear one or more slots |

Treat inventory permissions as sensitive. A cosmetic overlay should never
request them.

### Rendering and UI

| Capability | Purpose |
| --- | --- |
| `draw.2d.line`, `draw.2d.rect`, `draw.2d.circle` | Draw 2D primitives |
| `draw.2d.text`, `draw.2d.update`, `draw.2d.remove` | Create and manage text components |
| `draw.2d.image.show`, `draw.2d.image.update`, `draw.2d.image.remove` | Display and manage 2D images |
| `draw.3d.line`, `draw.3d.rect`, `draw.3d.ball` | Draw projected 3D primitives |
| `draw.3d.text`, `draw.3d.image` | Display world-anchored content |
| `ui.create`, `ui.open`, `ui.close`, `ui.destroy` | Manage a client UI surface |
| `ui.prompt.confirm` | Ask the player for a confirmation |
| `texture.upload`, `texture.destroy` | Create and release a client texture |
| `texture.atlas.create` | Create a texture atlas |
| `animate.start`, `animate.stop` | Animate a supported UI or rendering property |

Rendering permissions do not authorize arbitrary code execution. A script
still operates through PJB's defined drawing and UI types.

### Audio and microphone

| Capability | Purpose |
| --- | --- |
| `audio.play`, `audio.stop` | Play or stop a one-shot client sound |
| `audio.stream.start`, `audio.stream.stop` | Start or stop a PCM playback stream |
| `audio.stream.set_volume` | Change stream volume |
| `audio.stream.pause`, `audio.stream.resume` | Pause or resume a stream |
| `microphone.start`, `microphone.stop` | Capture local microphone audio |
| `microphone.set_mute` | Mute or unmute capture output |
| `microphone.get_state` | Read capture state |
| `microphone.level.subscribe`, `microphone.level.unsubscribe` | Subscribe to input-level reports |
| `microphone.vad.set` | Configure voice-activity detection |
| `voice.subscribe`, `voice.unsubscribe` | Listen to a server-relayed speaker stream |

Microphone capture is especially sensitive. The client should make the
recording state visible, provide a reliable mute action, and stop capture when
the owning execution or permission ends.

### Messaging and resources

| Capability | Purpose |
| --- | --- |
| `network.custom.send` | Send feature-specific data to the server |
| `chat.send` | Send a chat message through the supported chat operation |
| `chat.send.client` | Send a client-side chat or command action |
| `resources.fetch` | Read a named resource registered by the server |
| `client.pref.get`, `client.pref.set` | Read or change client preferences |

A custom data message is not a capability RPC. The channel and payload schema
belong to the feature author. See [Communication](../api/communication.md).

## Sandbox host operations

Not every supported operation is dispatched through the Java
`CapabilityRegistry`. The client host also provides dedicated handlers for
common sandbox operations. They are still permission-checked capabilities:
the different dispatch path is an implementation detail, not a weaker
security model.

### Script execution and diagnostics

| Capability | Purpose |
| --- | --- |
| `script.run` | Allow the client to execute a server-provided script |
| `logger.info` | Write informational diagnostics |
| `logger.warn` | Write warning diagnostics |
| `logger.error` | Write error diagnostics |
| `script.control.start` | Start another registered client script |
| `script.control.stop` | Stop another registered client script |
| `script.control.reload` | Restart another registered client script |

`script.run` is a prerequisite for executing a server-provided registration.
The `script.control.*` capabilities are separate because they allow one
script to change the execution state of another registration.

### Player fields

Player state uses a field-specific read grant. A write uses the separate
`player._rw.` namespace.

| Capability form | Purpose |
| --- | --- |
| `player.pos` | Read the local player's position |
| `player.velocity` | Read the local player's velocity |
| `player.name` | Read the local player's name |
| `player.health` | Read the local player's health |
| `player.uuid` | Read the local player's UUID |
| `player.yaw` | Read the local player's yaw |
| `player.pitch` | Read the local player's pitch |
| `player._rw.pos` | Change the local player's position |
| `player._rw.velocity` | Change the local player's velocity |
| `player._rw.yaw` | Change the local player's yaw |
| `player._rw.pitch` | Change the local player's pitch |

The player helper and property accessors are convenience wrappers over these
operations. A read grant does not imply the corresponding write grant.

### Inventory and script storage

| Capability | Purpose |
| --- | --- |
| `inventory.list` | List the visible local inventory |
| `inventory.get` | Read one inventory slot |
| `inventory.set` | Set a slot through the supported inventory host operation |
| `inventory.clear` | Clear one or all local inventory slots |
| `storage.get` | Read a value from the current script's storage |
| `storage.set` | Store a value in the current script's storage |
| `storage.list` | List keys in the current script's storage |
| `storage.delete` | Delete a value from the current script's storage |

Storage is scoped to the script execution/registration rather than being a
server-wide shared key/value store. The target storage contract also isolates
values by server identity. See [Storage](../api/storage.md).

Inventory operations read or mutate the client's local view. They are not a
server-authoritative inventory transaction.

### Menus and request data

| Capability | Purpose |
| --- | --- |
| `menu.create` | Create a menu surface |
| `menu.add` | Add a component using a component type in the arguments |
| `menu.add_button` | Compatibility form for adding a button |
| `menu.add_<type>` | Add a supported menu component type |
| `menu.addTooltip` | Attach a tooltip to a component |
| `menu.add_tooltip` | Permission name for tooltip attachment |
| `menu.open` | Open a created menu |
| `menu.close` | Close a menu |
| `server.request` | Request a server-registered value by key |

The component-specific `menu.add_<type>` form supports the component names
accepted by the menu host, including `button`, `label`, `checkbox`,
`slider`, `textbox`, `progress`, `dropdown`, `listbox`, `image`,
`iconbutton`, `toggle`, `spinner`, `colorpicker`, `canvas`, `tabs`,
and `panel`.

The generic `ui.*` capability family and the menu compatibility operations
are distinct public names. A grant for `ui.create` can authorize component
creation through the supported generic path; it does not implicitly grant
menu opening, closing, or tooltip operations.

`server.request` is a keyed request for a value registered by the server.
It is not an arbitrary method call or a general-purpose database query. See
[Communication](../api/communication.md).

## Capability naming

Names are lowercase, dot-separated identifiers. Use a stable group and
operation name, for example `raycast.cast` or `microphone.start`.

Prefer separate capabilities for operations with meaningfully different
security impact. Read and write actions should not share a grant by default.
Subscriptions that reveal user input should be independently permissioned.

Capability names form part of the server/client API contract. Renaming one is
a compatibility change even when its Java implementation has not changed.

## Argument and result conventions

Capability arguments and results are structured values. Use plain objects,
arrays, strings, numbers, booleans, and null where the capability contract
allows them.

A successful call returns its result. A failed operation carries a stable
machine-readable error code and a human-readable message.

~~~javascript
try {
    const metrics = pjb.call("metrics.get", {});
    pjb.logger("metrics").info(JSON.stringify(metrics));
} catch (error) {
    pjb.logger("metrics").warn(error.code + ": " + error.message);
}
~~~

Do not use a successful empty object to represent an error. Do not overload
a valid zero value to mean permission denial.

## Permission enforcement

The client checks the grant immediately before the protected action. It must
not rely solely on validation performed by the Python package or on a script's
self-declared list.

Every capability registration needs a security review that identifies:

- The information it can reveal.
- The actions it can perform.
- Whether it can continue producing data after the initiating call returns.
- Which resources it creates and how they are cleaned up.
- What happens when its grant is revoked.

## Adding a capability

A new capability needs a public name, argument schema, result schema, error
codes, required permission, JavaScript wrapper where appropriate, WebAssembly
host support, and Python-facing wrapper where the operation is useful from
the server.

The new operation must be included in the documented registry and tested for
both allowed and denied calls. Do not add a capability only to a Java switch
statement and assume the public API is complete.
