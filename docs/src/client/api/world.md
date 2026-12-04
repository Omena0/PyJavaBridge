---
title: Client world and player APIs
subtitle: Query the world as rendered and known by a player's client
---

# Client world and player APIs

Client world APIs answer questions from the player's client context. They are
useful for overlays, target selection, local effects, and features that depend
on what the player can currently see.

They are not a replacement for server-authoritative game logic. The server
must validate any consequential action using its own authoritative state.

## Client and server state are different

A client-side query reports the state available to that player. It may be
limited by render distance, visibility, loaded chunks, or client prediction.

Use a server-side Python API for authoritative game rules, inventory changes,
permissions, and world mutations. Use a client API when the feature needs
client-local information or presentation.

## Raycasting

A raycast starts from the player's view and reports the first supported hit
within the requested distance.

~~~javascript
pjb.capabilities(["raycast.cast"]);

const hit = pjb.raycast({
    max_distance: 32,
    include_fluids: false
});

if (hit.hit) {
    pjb.logger("target").info(
        "Hit " + hit.type + " at " + JSON.stringify(hit.position)
    );
}
~~~

A hit result should identify whether a hit occurred and provide the relevant
block or entity description and hit position. A miss is a successful query
with `hit: false`, not a capability failure.

The query may optionally include fluids. Keep maximum distance bounded to
what the feature needs.

## Entity queries

Use entity listing for a broad nearby scan and a filtered query when the
feature needs a narrower result set.

~~~javascript
pjb.capabilities(["entities.list", "entities.query"]);

const nearby = pjb.entities.list({
    max_distance: 24
});

const hostile = pjb.entities.query({
    type: "hostile",
    max_distance: 32,
    exclude_self: true
});
~~~

Entity results are snapshots. Do not retain them as if they were live Java
entity objects. A later event or another client tick can invalidate the
observation.

The public result should expose documented identifiers, type information,
positions, and relevant properties. It must not expose arbitrary Java
references to the script.

## Player state

The client player helper exposes selected properties and operations:

~~~javascript
const player = pjb.Player();

const position = player.pos;
const health = player.health;
const heading = { yaw: player.yaw, pitch: player.pitch };
~~~

Protected fields require field-specific capability grants. Reading health
must not implicitly grant permission to change position. A client property
read represents the current value at the time of access; a value copied into
a local variable is a snapshot.

For mutations, use the narrowest supported operation and understand whether
it changes local presentation or sends an action to the game. Do not use
client-side mutation as an authoritative server state change.

## Inventory

Inventory access is separate from ordinary player-state access.

~~~javascript
pjb.capabilities(["inventory.list", "inventory.get"]);

const inventory = pjb.inventory();
const slots = inventory.list();
const selected = inventory.get(0);
~~~

A client inventory view may differ from authoritative server state during
prediction or synchronization. Use it for client-side display or interaction
hints, not as proof that an item transaction succeeded.

Inventory mutation capabilities such as `inventory.set` and
`inventory.clear` are more sensitive. They should be requested only for a
specific feature that genuinely needs those actions.

## Particles

Client-side particles create a local visual effect. They do not prove that a
server-side world event happened.

~~~javascript
pjb.capabilities(["particles.spawn"]);

pjb.particles.spawn({
    particle: "minecraft:flame",
    x: 10,
    y: 65,
    z: -4,
    count: 12,
    spread: 0.4,
    vx: 0,
    vy: 0.08,
    vz: 0
});
~~~

Use a valid particle identifier and modest counts. Repeated high-volume
particle calls can consume frame time and make the client difficult to use.

When the effect needs to be visible to all players, use the server's particle
API rather than sending each client an independent local effect.

## Client metrics

Metrics can help a feature adapt presentation or help diagnose a performance
problem.

~~~javascript
pjb.capabilities(["metrics.get"]);

const metrics = pjb.metrics.get();
~~~

Metrics may include frame time, memory use, or other supported measurements.
Treat them as diagnostic observations, not a stable benchmark or a guarantee
about hardware performance.

Do not upload detailed client metrics to a server without a clear feature
purpose and player-facing explanation.

## Freshness and caching

World and player values are time-sensitive. A raycast from one tick does not
remain valid indefinitely, and an entity can leave the client's loaded area.

PJB should provide current values at the point of a property read or query.
When a script copies those values, the copy is an ordinary snapshot.

Do not invent a long-lived cache for a value whose freshness matters to the
feature. Subscribe to an event or perform a new bounded query when a fresh
observation is required.

## Error handling

A query may fail because the player is not in a world, the requested
capability is not granted, the arguments are invalid, or the local client
cannot provide the requested information.

A normal miss is not an error. An unavailable world is not a normal miss.
Keep those cases separate so the user interface can explain the result
accurately.

## Security and authority

Never accept a client-side observation as proof that the player is entitled
to perform a server-side action. The client can report useful information, but
the server remains responsible for validating authoritative game state.

Use client queries to improve responsiveness and presentation. Use server
logic to decide outcomes that matter to gameplay, persistence, or security.
