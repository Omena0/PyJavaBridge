---
title: Server-side client API
subtitle: Register, manage, and communicate with client features from Python
---

# Server-side client API

The Python client API is the control plane for client features. It lets a
server script address a player's PJBClient session, register JavaScript or
WebAssembly programs, request permissions, and exchange application data.

Import the process-wide entry point from `bridge.client_mod`:

~~~python
from bridge.client_mod import client

session = client.session(player)

if await session.is_available():
    await session.send_data("example:welcome", {"version": 1})
~~~

This API runs on the server. It does not execute client source inside Python.

## Pages

| Page | Scope |
| --- | --- |
| [Python API](python.md) | Entry point, defaults, awaitable tasks, results, and errors |
| [Player sessions](sessions.md) | Per-player availability, capabilities, preferences, and operations |
| [Registries](registries.md) | Scripts, resources, request data, and registration ownership |
| [Server/client events](events.md) | Client-originated data and permission-change notifications |
| [Server-list status](status.md) | Pre-join feature advertisement and rich status responses |

## Two sides of the feature

A typical client feature has a Python component and a client component.

Python owns server policy and registration:

~~~python
from bridge.client_mod import client

client.scripts.register(
    "target-overlay",
    SOURCE,
    auto_start=True,
    capabilities=["raycast.cast", "draw.2d.text"],
    metadata={"description": "Show the selected target"},
)
~~~

The client source owns local input, rendering, and interaction:

~~~javascript
pjb.capabilities(["raycast.cast", "draw.2d.text"]);

pjb.on("tick", () => {
    const target = pjb.raycast({ max_distance: 32 });
    updateTargetOverlay(target);
});
~~~

The two programs communicate through PJB's supported capability and
application-message interfaces. They do not share memory or Python globals.

## API ownership

The module-level `client` object owns process-wide registries and defaults.
A `ClientSession` is a handle for one server-side player. The session does
not own the player's client connection and does not create one.

A registered client script belongs to the server's client-script registry.
It does not belong to the Python module that registered it.

## Design contract

These pages document the intended public client API. They are not a report of
which methods happen to be wired in the current bridge adapter. In
particular, the target distinguishes script stop from unregister, supports
static and dynamic registration, and keeps registration lifetimes independent
from Python module lifetimes.

Known implementation differences are recorded in
`design_docs/CLIENTMOD_GAP.md`. The target behavior is defined by
`design_docs/zen.md` and `design_docs/design.md`.
