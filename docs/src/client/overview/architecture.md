---
title: Client architecture
subtitle: How Python, the server plugin, PJBClient, and client scripts fit together
---

# Client architecture

The client side extends server features onto the player's Minecraft client.
Python remains the server authoring language; JavaScript and WebAssembly run
where client state, input, and presentation are available.

PJB keeps platform details behind its own APIs. A script author should not
need to understand Fabric internals, the server transport, or the wire format
used for messages.

The play-session transport uses a dedicated TCP connection. PJBClient first
requests public status using `{username, uuid?, client: {protocol, version}}`;
a status-only probe may omit the UUID. After joining, the client requests a
one-time bind token over the authenticated Minecraft connection. The server
derives the player identity from that connection, binds the token to the
player's UUID and source address, and expires it after 60 seconds.

## Components and responsibilities

| Component | Responsibility |
| --- | --- |
| Server Python runtime | Registers scripts, chooses players, asks for permissions, and sends application data |
| Paper plugin | Owns server registrations, player association, session state, and distribution |
| PJBClient Fabric mod | Connects to the server, stores registrations, enforces grants, and hosts client execution |
| Client script runtime | Runs JavaScript or WebAssembly and dispatches local events |
| Capability host | Checks requested permissions and performs the corresponding client operation |

The Fabric mod is a generic client host. It is not a second Python
interpreter, and it does not expose the server's Bukkit or Paper API directly.

## Two different programs

A client script is not a Python file that gets copied to a player. The server
program and client program are separate artifacts:

~~~text
Server
  Python module
      |
      | register source, metadata, required capabilities
      v
  PyJavaBridge plugin
      |
      | registration manifest and content distribution
      v
Player
  PJBClient
      |
      | executes JavaScript or WebAssembly
      v
  PJB client API
      |
      +---- Minecraft client state and rendering
      |
      +---- server/client application messages
~~~

Python owns server policy and registration. The client program owns local
input, local presentation, and client-side queries. They communicate through
the PJB interfaces, not through shared process memory.

## The trust boundary

A client script is server-provided code running on a player's computer. The
player's client is not an extension of the server's trusted execution
environment.

PJB enforces permissions at the client capability boundary. Declaring a
capability in a script describes what it needs; it does not grant that
capability. Without a grant, the client rejects an operation before
performing the protected action.

Permission identity is tied to the server that received the grant. A grant for
one server can't authorize the same capability on another server.

The sandbox is also a boundary. Client scripts receive the PJB host API, not
unrestricted access to the operating system, filesystem, or network. See
[Sandbox and isolation](../security/sandbox.md).

## Capability calls and application messages

There are two distinct reasons to cross the server/client boundary.

**Capability calls** ask the other side to perform a defined PJB operation.
For example, Python may request a client raycast, or a client script may send
a chat message through a granted capability.

**Application messages** carry data for a feature designed by the server
author. The sender chooses a channel and a payload shape. PJB transports the
data but does not define the feature's schema.

Do not turn every custom message into a remote method call. Keep application
protocols explicit and version them when both sides need to evolve together.

## Client script lifetime

A registered script has a registration lifetime and an execution lifetime.
Registration describes the source and its requirements. Execution is one
running instance of that source.

The lifecycle looks like this:

1. The server registers the source and metadata.
2. The client stores the registration and its content identity.
3. The client obtains any required permissions from the player.
4. The client starts the script according to its startup policy.
5. The script runs until stopped, unregistered, or the client runtime ends.
6. Reconnecting restores registrations that have not been unregistered.

A stop operation destroys the current execution state but retains the
registration. Unregister removes the registration itself. See
[Script lifecycle](../scripting/lifecycle.md).

## Content distribution

The server owns source and resource registrations. The client keeps local
copies so that unchanged content does not need to be transferred on every
join.

A content hash identifies a particular source revision. When the client has a
matching cached revision, it can reuse that copy. When the revision is absent
or differs, the client fetches the source again.

A changed script is applied on a later client join; it is not hot-swapped into
a running execution. Resource assets follow the same content-identity
principle, with a server-provided revalidation lifetime.

These are public lifecycle rules. Packet numbers, socket framing, and
serialization are implementation details and may change independently.

## Independent state

The server Python runtime and the client runtime do not share process state.
They communicate only through supported PJB interfaces.

In particular:

- A Python global is not a client-script global.
- A Python task's cancellation does not stop a client script.
- A Python module reload does not silently unregister its client registrations.
- Client-side local state is not automatically a live Python object.
- A copied message payload is data, not a shared mutable object.

Keep ownership explicit when a feature spans both runtimes.

## Where to go next

Read [Installation and connection](installation.md) before testing on a
server. Use [Your first client script](first_script.md) for a complete
registration example.

Implementation notes and source differences are tracked separately in
`design_docs/CLIENTMOD_GAP.md`.
