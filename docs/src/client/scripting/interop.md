---
title: JavaScript and WebAssembly interoperability
subtitle: Shared client concepts without a shared source language
---

# JavaScript and WebAssembly interoperability

JavaScript and WebAssembly are two ways to write a client script. They are
not two different permission systems or two unrelated feature APIs.

PJB defines the client-facing concepts. The selected language determines
how a program calls those concepts, but it does not change what a player has
granted.

## Shared host concepts

Both language paths use the same conceptual services:

- Capability declaration and permission checks.
- Client events and execution lifecycle.
- Structured capability arguments and results.
- Logging and diagnostics.
- Server/client application messages.
- Client resources and script-owned state.

A capability added to the client API should be available through the
permission-checked host model regardless of whether the caller is JavaScript
or WebAssembly.

## JavaScript as the reference surface

JavaScript receives a global `pjb` object. It provides convenience wrappers
for commonly used features and a generic capability-call path:

~~~javascript
pjb.capabilities(["logger.info", "raycast.cast"]);

const hit = pjb.call("raycast.cast", {
    max_distance: 24
});

pjb.logger("interop").info(
    "Raycast hit: " + Boolean(hit.hit)
);
~~~

The convenience layer should remain thin. It should not implement a second
security policy or bypass capability validation.

## WebAssembly through host imports

WebAssembly does not receive JavaScript objects directly. It calls a narrow
host interface and exchanges structured values through its linear memory.

The host performs the same capability lookup and permission check used by
JavaScript. Result conversion is an ABI concern; capability meaning is not.

See [WebAssembly scripts](wasm.md) for the module boundary and its versioned
host interface.

## Data ownership

Values passed between scripts or runtimes are messages, not shared mutable
Python or JavaScript objects.

A sender should construct a payload that is complete for the operation. A
receiver should validate the payload and treat it as data owned by that
receiver after decoding.

Do not assume that mutating a received object changes the sender's copy.
Likewise, do not assume that a client-side player snapshot updates itself
when the underlying Minecraft state changes.

## Communicating with the server

Use a defined PJB capability for a capability operation. Use a named data
channel for application-specific messages:

~~~javascript
pjb.network.send("example:settings", {
    theme: "dark",
    show_hud: true
});
~~~

The server receives the message as a custom-data event. A matching channel
and payload contract must be implemented on both sides.

PJB transports the message but does not infer a Python function name from
the channel or impose a single application RPC format.

## Communicating between client scripts

The design contract allows client scripts to share a common sandbox and to
communicate with, start, or stop other registered client scripts. A failure
in one script must not terminate unrelated scripts.

The exact cross-script addressing and message API is intentionally not
specified here. It must be defined as a PJB-owned public abstraction rather
than exposed through private sandbox-manager objects or process identifiers.

Until that API is finalized, use explicit server-mediated channels for
communication between independently registered features. Do not depend on
private host internals to reach another script.

## Cross-language compatibility

When two programs communicate, agree on the payload schema independently
of the implementation language.

A useful message contract defines:

- A stable channel or message name.
- A schema version when the shape may evolve.
- Required and optional fields.
- The meaning of absent and null values.
- Error responses and retry behavior.
- Whether message order matters.

For example, a HUD settings message can be represented as a JSON object in
either language. The receiver should validate values such as booleans and
color names rather than trusting a payload merely because it came from the
same server.

## Avoid leaking implementation details

The following are not application contracts:

- Sandbox process identifiers.
- Standard input/output framing.
- Internal Java class names.
- Internal request queues.
- The particular serialization library used by a release.
- Private event-dispatch methods.

A change to the client transport should not force client scripts to change
their feature logic. A change to the WebAssembly host ABI should be versioned
separately from capability semantics.

## Designing a new cross-runtime feature

Start by defining the capability or message contract. Decide which side owns
the authoritative state and which side needs to react to changes.

Then choose where the logic belongs:

- Put server-authoritative game rules in Python.
- Put input, presentation, or client-local queries in a client script.
- Use a capability for a standard operation.
- Use a custom channel for feature-specific application data.

The result should remain understandable without reading the server's Java
adapter or the client's implementation classes.
