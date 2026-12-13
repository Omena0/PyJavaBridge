---
title: Client scripting
subtitle: Extend server features onto the player's Minecraft client
---

# Client scripting

PyJavaBridge can run server-provided JavaScript and WebAssembly programs on a
player's client through PJBClient. This lets a server feature react to local
events, inspect client-side state, draw overlays, present interfaces, and
communicate with the server without moving Python onto the client.

A client script is a separate program with its own registration, permissions,
and execution lifetime. It is not a server Python script serialized and
executed remotely.

## Start here

| Topic | What it covers |
| --- | --- |
| [Architecture](overview/architecture.md) | Components, responsibilities, trust boundaries, and script lifetime |
| [Installation](overview/installation.md) | Installing PJBClient and preparing the server |
| [First script](overview/first_script.md) | A complete JavaScript script registered from Python |

## API reference

### Scripting

| Page | What it covers |
| --- | --- |
| [Authoring](scripting/authoring.md) | JavaScript entry points, event handlers, timers, storage, and capability calls |
| [Lifecycle](scripting/lifecycle.md) | Registration, start, stop, unregister, reconnect, updates, and cleanup |
| [WebAssembly](scripting/wasm.md) | The WebAssembly host interface and module workflow |
| [Interoperability](scripting/interop.md) | Shared concepts across JavaScript, WebAssembly, and Python |

### Security

| Page | What it covers |
| --- | --- |
| [Permissions](security/permissions.md) | Server-scoped grants, consent, runtime requests, and revocation |
| [Capabilities](security/capabilities.md) | Capability groups, permission names, and host enforcement |
| [Sandbox](security/sandbox.md) | Isolation, ambient authority, resource ownership, and limits |

### Client API

| Page | What it covers |
| --- | --- |
| [Events](api/events.md) | Client ticks, input, chat, keybinds, and server messages |
| [World and player](api/world.md) | Raycasting, entities, player state, inventory, particles, and metrics |
| [Rendering](api/rendering.md) | 2D and 3D drawing, images, textures, and animation |
| [UI](api/ui.md) | Menus, components, confirmation prompts, and interactions |
| [Audio and voice](api/audio.md) | Playback, PCM streams, microphone capture, and voice relay |
| [Storage and resources](api/storage.md) | Script storage, preferences, content hashes, and server assets |
| [Communication](api/communication.md) | Custom data channels, request data, schemas, and delivery |

### Server-side Python API

| Page | What it covers |
| --- | --- |
| [Python API](server_api/python.md) | The `bridge.client_mod` package and its shared conventions |
| [Player sessions](server_api/sessions.md) | Availability, permissions, capability calls, and session operations |
| [Registries](server_api/registries.md) | Static and dynamic scripts, resources, and request data |
| [Events](server_api/events.md) | Incoming client data and permission changes |
| [Server-list status](server_api/status.md) | Pre-join advertisements and rich server status |

## Where code runs

Server scripts run as Python modules in the server-side PJB runtime. They own
server-side registrations and use the Python API.

Client scripts run on the player's machine. They are written in JavaScript or
compiled to WebAssembly, and interact with Minecraft through the PJB client
host API.

These runtimes have different languages, permissions, and lifetimes:

- Python code executes on the server and can use server-side PJB APIs.
- JavaScript or WebAssembly executes on the client and can use only the client
  host interfaces granted to that server.
- Python registers and manages client scripts, but does not execute their
  source code.
- Client code only runs when the player has a compatible PJBClient installation.
- Unloading the Python script that registered a client script does not
  implicitly unregister that client script.

## A minimal client script

A client script uses the global `pjb` object provided by PJBClient:

~~~javascript
pjb.capabilities([
    "logger.info",
    "keybinds.register",
    "events.keybind"
]);

const log = pjb.logger("example");

pjb.keybinds.register("example-hotkey", "K", () => {
    log.info("Pressed K");
});
~~~

The example declares what it needs, asks the host to observe a specific key,
and handles the resulting local event. A declaration is not a grant: the
player still controls whether the server receives that permission.

## Registering it from Python

The server-side Python API owns distribution. A typical dynamic registration
looks like this:

~~~python
from bridge.client_mod import client

SOURCE = '''
pjb.capabilities(["logger.info"]);
pjb.logger("welcome").info("Client script started");
'''

client.scripts.register(
    "welcome",
    SOURCE,
    auto_start=True,
    capabilities=["logger.info"],
)
~~~

The registration is server-owned. PJB sends a manifest to clients, checks the
content identity, and transfers source when the client needs it. See
[the Python API](server_api/python.md) and
[script registries](server_api/registries.md).

## The client mod is the execution host

A server does not install code into an arbitrary vanilla client. The player
installs PJBClient once; compatible servers can then provide scripts through
the PJB interface.

The client mod supplies the scripting runtime, sandbox, permission UI,
capability implementations, and connection to the server. Individual servers
do not need to publish a separate Fabric mod for every client-side feature.

## How the client API is organised

Client scripts run in the player's game through PJBClient. Python registers
and manages them from the server; it does not execute the client source.

| Area | Public interface |
| --- | --- |
| JavaScript | The global `pjb` object and its feature-specific wrappers |
| WebAssembly | The host imports described in [WebAssembly](scripting/wasm.md) |
| Server Python | The `bridge.client_mod` package and per-player `ClientSession` |
| Permissions | Player grants scoped to the connected server |
| Application data | Named channels with feature-defined payloads |

The client API pages describe the public interfaces and how to use them.
Implementation differences are tracked separately in
`design_docs/CLIENTMOD_GAP.md`.

