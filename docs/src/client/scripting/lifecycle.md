---
title: Script lifecycle
subtitle: Registration, execution, persistence, updates, and cleanup
---

# Script lifecycle

A client script has a registration lifetime and an execution lifetime. They
have different jobs: registration records what the server distributes,
while execution is one running instance.

This distinction is central to the PJB client design.

## Registration and execution

A registration describes a script that a server is allowed to provide to a
player's client. It contains an identity, source revision, language or
format, startup policy, required capabilities, and metadata.

An execution is one running instance of that registered source. It owns
volatile JavaScript state, event handlers, timers, and other resources
created by the current run.

Stopping an execution does not remove its registration. Unregistering
removes the registration itself.

## Ways to provide scripts

There are two ways to provide a client script.

**Static distribution** places script files under the server's
`scripts/client/` directory. This is appropriate for scripts that are part
of the server installation and should be distributed consistently.

**Dynamic registration** registers source from Python:

~~~python
from bridge.client_mod import client

client.scripts.register(
    "hud",
    source,
    auto_start=True,
    capabilities=["draw.2d.text", "draw.2d.update"],
    metadata={"description": "Player HUD"},
)
~~~

Both paths feed the same server-owned registration model. They should not
create separate execution semantics or permission rules.

## Registration identity

A registration needs enough information to determine whether the client has
the correct source revision and whether it may start.

| Field | Purpose |
| --- | --- |
| Name | Stable identity within the server's namespace |
| Format | JavaScript or WebAssembly |
| Source identity | Content hash for cache validation |
| Startup policy | Whether the client should start it automatically |
| Capabilities | Permissions the script requires |
| Metadata | Descriptive and runtime-specific registration information |

The registration's wire encoding is an internal detail; scripts use
the Python registration API. The server and client use the same registration fields and meanings.

Names should be stable across server restarts. Registering the same feature
under a fresh random name each time defeats caching and cleanup.

## Starting a script

A script can start automatically when its registration is synchronized, or
another authorized client script can start it later.

A start is eligible only when the client has the permissions required by the
registration. If permission is missing, the script remains registered and
waiting; it does not partially execute protected operations.

A start creates a fresh execution state. Top-level JavaScript initialization
runs again, event handlers are installed again, and timers begin from the
new execution.

## Stopping a script

Stop the current execution while preserving the registration:

~~~javascript
pjb.capabilities(["script.control.stop"]);
pjb.script.control.stop("hud");
~~~

Stopping releases execution-owned resources. Event handlers, subscriptions,
timers, and temporary rendering components do not remain active after the
execution ends.

A stopped registration can be started again later. Its source and declared
requirements remain available.

## Unregistering a script

Unregister removes the script from the server's distribution registry and
from the client's persisted registration set:

~~~python
from bridge.client_mod import client

client.scripts.unregister("hud")
~~~

After unregistering, the script is not restored on the next join. The
client should also discard the associated cached identity and execution
resources according to the registration's ownership rules.

Unregister is not a synonym for stop. A server that wants a script to remain
available but temporarily inactive, stop the script instead.

## Reconnect behavior

Client registrations persist across disconnects and reconnects until either
the server or the player unregisters them.

The client stops active execution when its game connection ends. On the next
join, the server and client reconcile the current registration manifest:

1. The server advertises the registrations it still owns.
2. The client compares each source identity with its local cache.
3. Matching cached source can be reused.
4. Missing or changed source is transferred.
5. The client evaluates permission requirements.
6. Eligible auto-start scripts begin a new execution.

This is why a server-side Python reload can't implicitly unregister
client scripts. The registration is not owned by the Python module's process.

## Updating a script

A changed source revision is not hot-swapped into a running execution. The
new revision is applied on a later client rejoin, after the client observes
the changed source identity and fetches the new content.

This rule keeps update behavior predictable. A feature can't have half of
its event handlers running old code while a new version replaces only part of
its state.

An explicit stop followed by start is different: it restarts the currently
registered revision. It does not mean that an unseen server-side source
change has been downloaded.

## What happens when a script fails

A script can fail during initialization or later while handling an event.
PJB should attribute the failure to that script and stop or mark only the
affected execution.

Unrelated client scripts continue running when one script fails. When a
script depends on another, the dependency is identified so that failures can
be attributed to the right script.

Do not make one script's exception terminate the entire client scripting
runtime.

## Ownership rules

The registration belongs to the server's client-script registry. The
execution belongs to that registration. The Python process that created the
registration is not its owner.

This gives the following behavior:

- Reloading a Python module does not unregister the client script.
- Stopping a client script does not remove the registration.
- Unregistering removes the durable identity and prevents future restoration.
- Disconnect ends active execution but retains registered source.
- A client script's failure does not invalidate unrelated registrations.

## Resource cleanup

When implementing a new client capability, classify its resources as either
registration-owned or execution-owned.

Execution-owned examples include event subscriptions, key state observers,
timers, transient UI, and temporary audio streams. Registration-owned
examples include the source revision, startup policy, and declared
capability list.

A stop operation should release execution-owned resources. An unregister
operation should additionally remove registration-owned state and invalidate
the corresponding cache entry.
