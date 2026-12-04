---
title: Python client API
subtitle: The public bridge.client_mod package and its shared conventions
---

# Python client API

The Python package `bridge.client_mod` exposes the server-side API for
communicating with PJBClient. It is an extension of the server runtime, not a
second client runtime.

The normal entry point is the module-level `client` object.

## Import and inspect the API

~~~python
from bridge.client_mod import (
    CapabilityError,
    ClientModError,
    ClientTimeoutError,
    Event,
    JsonObject,
    PermissionDeniedError,
    SessionUnavailableError,
    client,
)

info = client.describe()
print(info.debug, info.timeout, info.prompt_timeout)
~~~

The package also exports result types, status data classes, resource and
registration types, and the feature namespace classes. Import only the types
a script needs.

## The client manager

The `client` object is process-wide. Its main attributes are:

| Attribute | Purpose |
| --- | --- |
| `defaults` | Default timeout and diagnostics settings |
| `scripts` | Client-script registration registry |
| `resources` | Server-owned resources distributed to clients |
| `request_data` | Key/value data available to client requests |
| `status` | Server-list status and pre-join advertisements |
| `events` | Handlers for messages and client permission changes |

Use `client.session(player)` to obtain the per-player interface. Do not store
player-specific state in process-wide registries unless the data is
intentionally shared.

## Defaults

The process-wide defaults apply when a method does not receive an explicit
timeout:

~~~python
client.defaults.timeout = 2.0
client.defaults.prompt_timeout = 90.0
client.defaults.debug = True
~~~

Timeout values are expressed in seconds. A timeout passed to one operation
takes precedence over the process-wide default.

Debug logging should be enabled only when diagnosing client behavior. It
records request identity, capability name, and timing information; it can
produce substantial logs on busy servers.

## Operations return ClientTask

Client API operations are awaitable. The operation begins when the method is
called, and the returned task represents its eventual result or exception.

~~~python
session = client.session(player)

pending = session.world.raycast(max_distance=32)

# The request was already started. Await it when the result is needed.
hit = await pending
~~~

A caller may await immediately, retain the task and await it later, or
intentionally discard it for fire-and-forget behavior. Discarding a task does
not convert a failing operation into a successful one; the configured
diagnostics path must keep actual failures observable without routine noise.

Properties such as `session.player` are synchronous local references. Do not
design a property that returns an awaitable for a remote operation. Use a
method when a request or result is involved.

## JSON value model

The client API exchanges structured values described by `JsonValue` and
`JsonObject`.

A JSON value may be a string, integer, float, boolean, null, sequence, or
string-keyed mapping containing other JSON values. Binary data uses an
explicit byte or encoded-resource path rather than arbitrary Python objects.

Keep messages small and purpose-built. Large assets belong in the resource
registry; audio belongs in the audio streaming API.

## Results and exceptions

Expected failures are represented by a stable exception hierarchy:

| Exception | Meaning |
| --- | --- |
| `ClientModError` | Base exception for the client API |
| `SessionUnavailableError` | Player has no active PJBClient session |
| `ClientTimeoutError` | The request did not complete before its deadline |
| `InvalidArgumentError` | A Python argument does not satisfy the API contract |
| `CapabilityError` | The client reported a capability failure |
| `PermissionDeniedError` | The player has not granted the required capability |

All client API errors derive from `ClientModError`, which derives from
`BridgeError`.

Use `try_call` when a caller prefers an explicit result type instead of an
exception:

~~~python
from bridge.client_mod import Err, Ok

result = await session.try_call(
    "raycast.cast",
    {"max_distance": 32},
)

if isinstance(result, Ok):
    use_hit(result.value)
elif isinstance(result, Err):
    log_client_error(result.error)
~~~

Do not catch `ClientModError` and silently convert every failure to an empty
mapping. Distinguish an unavailable client from a denied capability and an
operation failure.

## Generic capability calls

Typed session namespaces cover common operations. `session.call` is the
escape hatch for a capability that does not yet have a convenience method.

~~~python
result = await session.call(
    "particles.spawn",
    {
        "particle": "minecraft:flame",
        "x": 10,
        "y": 65,
        "z": -4,
        "count": 12,
    },
)
~~~

Capability names are validated before dispatch. Invalid names should fail
locally with `InvalidArgumentError`; valid but ungranted operations fail
with `PermissionDeniedError`.

## Diagnostics

Use `client.describe()` to inspect process-wide defaults and subscriptions.
Use the normal PJB logger for server-side diagnostics and `client.defaults.debug`
when request-level tracing is needed.

Avoid logging full payloads that contain user data or large binary content.
Include the player identity and feature context in diagnostics so a timeout
can be associated with the relevant session.

## Design boundaries

The Python package owns the public API shape, argument validation, useful
typing, and error conversion. The Java server adapter and client transport
are backends.

Do not expose a Java facade method or wire packet as a public Python API just
because it exists internally. A backend change should not require feature
scripts to learn a different protocol.
