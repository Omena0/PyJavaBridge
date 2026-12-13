---
title: Client registries
subtitle: Register scripts, named assets, and values distributed to clients
---

# Client registries

The module-level `client` object owns server-side registries for programs and
data made available to PJBClient. Registries are process-wide; they are not
attached to a particular Python player wrapper.

Use stable names. Registrations belong to the server's client integration, not to the Python file that created them.

## Client scripts

A client script is JavaScript or WebAssembly source executed by PJBClient.
Register it from a server Python script:

~~~python
from bridge.client_mod import client

client.scripts.register(
    "welcome",
    SOURCE,
    auto_start=True,
    capabilities=["logger.info"],
    metadata={
        "format": "js",
        "description": "Welcome overlay",
    },
)
~~~

The name is unique within the server's script registry. A registration
contains its source identity, format, startup policy, capabilities, and
metadata.

The server distributes registrations to joining clients. A hash manifest
lets the client reuse a cached source revision and fetch only missing or
changed content.

## Ways to register scripts

Scripts can be distributed statically or registered dynamically from Python.

**Static scripts** live under the server's `scripts/client/` directory.
They are appropriate for features shipped as part of the server's deployment.

**Dynamic scripts** are registered from Python at runtime. They are useful
when source is generated, configured, or selected by a server-side feature.

Both paths use the same registration model, capability rules, cache behavior,
naming rules, and stop/unregister lifecycle.

## Startup policy

Set `auto_start=True` when a script should start after its requirements are
satisfied. Set it to `False` when another client script or an explicit
server/client action will start it later.

A script that is waiting for permissions remains registered but can't
partially execute. The player may grant the missing capabilities later, at
which point eligible auto-start scripts can start.

## Unregistering

Unregistering removes a registration from the server's distribution registry:

~~~python
client.scripts.unregister("welcome")
~~~

The client removes the matching registration and its persistent source
identity. The script isn't restored on a later join.

Unregister is not a synonym for stop. Use the script control API to stop the
current execution while keeping the registration available.

Reloading the Python module that created a registration can't unregister
the client script. Its lifetime is deliberately independent from the Python
module's lifetime.

## Resource registry

Use `client.resources` for data that the client can fetch by a stable name:

~~~python
client.resources.register(
    "example/config.json",
    b'{"version":1,"accent":"#55aaff"}',
    content_type="application/json",
)
~~~

The resource is owned by the server registry. The client caches reusable
resource bytes locally and validates them by content hash.

Remove a resource from the registry when it should no longer be distributed:

~~~python
client.resources.unregister("example/config.json")
~~~

Use named resources for static assets. Do not use them as a generic proxy for
arbitrary URLs or as a replacement for small custom messages.

## Request-data registry

Request data is a key/value surface for small server-owned values that client
scripts can request by name:

~~~python
await client.request_data.set(
    "example:motd",
    {"text": "Welcome", "version": 1},
)
~~~

A client can request the value by key:

~~~javascript
const message = pjb.request("example:motd");
~~~

Remove data when it is no longer available:

~~~python
await client.request_data.remove("example:motd")
~~~

Do not publish player-private or security-sensitive information under a
globally accessible key. For per-player information, use the corresponding
player session and a targeted message.

## Who owns registrations?

A registry entry is owned by the server's client integration, not by the
Python file that happened to create it. This matters when Python modules are
reloaded, stopped, or fail.

The server provides explicit removal operations. A registration stays in
the registry when the Python module that created it is reloaded or removed.

## Separate script and resource caches

The client stores scripts and reusable resources in separate caches. A new
script source hash should not invalidate unrelated image or configuration
resources. A resource update should not change script registration identity.

A cache hit is a performance optimization, not proof of permission. Permission
requirements are checked independently of content hashes.
