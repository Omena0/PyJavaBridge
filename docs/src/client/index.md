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

## Documentation categories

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

## The two scripting environments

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
- A player must have a compatible PJBClient installation to run client code.
- Unloading the Python script that registered a client script does not
  implicitly unregister that client script.

## A minimal client script

A client script uses the global `pjb` object provided by PJBClient:

~~~javascript
pjb.capabilities([
    "logger.info",
    "events.keydown"
]);

const log = pjb.logger("example");

pjb.call("events.keydown", { key: "K" });

pjb.on("keydown", event => {
    log.info("Pressed " + event.key);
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

## Design contract

These pages describe the intended client contract, not a feature-by-feature
inventory of the current Java implementation. This distinction is deliberate:
the public docs should remain useful while the transport and runtime are being
redesigned.

The key contracts are:

- Client scripts are JavaScript or WebAssembly, not Python.
- The player grants capabilities to a particular server.
- A registration survives reconnects until it is explicitly unregistered.
- Stopping execution preserves the registration; unregistering removes it.
- Client-script lifetimes are independent of server Python module lifetimes.
- Script failures are isolated from unrelated client scripts.
- Server/client messages carry developer-defined data; PJB does not impose a
  universal RPC schema on application messages.

Known implementation differences are tracked in
`design_docs/CLIENTMOD_GAP.md`. The implementation task should use that gap
document alongside the [Zen of PyJavaBridge](../../../design_docs/zen.md) and
[the design specification](../../../design_docs/design.md).

