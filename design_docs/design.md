# PyJavaBridge Design and Specification

> **Status:** Working specification. Statements under **Contract** describe intended public behavior. Items marked **Open design** need a concrete implementation decision before they can be considered complete.

## 1. Purpose

PyJavaBridge (PJB) lets developers build Minecraft server and client functionality in Python without needing to understand Java, Bukkit, Spigot, Paper, or the client implementation. PJB defines the developer-facing model; platform APIs are replaceable implementation backends.

The priority order is:

1. Correct, unsurprising behavior and a complete high-level API.
2. A Pythonic API that is easy to learn and requires little boilerplate.
3. Reliable event delivery and coherent access to game state.
4. Performance, provided optimizations do not weaken the preceding guarantees.

This document specifies the intended design, not a promise that every part is already implemented. Internal transports and backend choices may change without changing the public contract.

## 2. System model

PJB has two distinct scripting environments:

- **Server scripts:** ordinary Python modules executed by the server-side Python runtime.
- **Client scripts:** server-provided JavaScript or WebAssembly programs executed on a player's client.

The server and client environments communicate through a PJB-provided channel. The protocol is a developer concern: PJB supplies message transport and suitable payload support, but does not impose a universal RPC framework.

The bridge implementation may use IPC, message serialization, queues, shared memory, or other mechanisms. These are internal details and must not leak into normal script APIs.

## 3. Public API design

### 3.1 Python-first surface

**Contract**

- The normal entry point is `from bridge import *`.
- The root namespace exposes a broad, curated `__all__` containing common functionality.
- Specialist features live in focused modules; extensions are imported from `bridge.extensions`.
- Public objects use Python conventions: properties, decorators, context managers, exceptions, iterators, and accurate type annotations.
- Public API typing should be useful to strict type checkers and editor completion, including generics where appropriate.
- Annotations are normally for static tooling. Runtime inspection is used only where behavior requires it, such as command registration.
- Reflection is not a supported public API. If reflection exposes a useful capability, PJB should provide a supported abstraction for it.

### 3.2 Events

**Contract**

- Each event has a dedicated event-specific type; a single untyped catch-all event object is not the public model.
- A handler's function name determines the event it handles. For example, a function named `player_join` is registered for that event when decorated with `@event`.
- Event handler parameters and event objects are typed precisely.
- Event handlers are managed by PJB. Async handlers are the default and are scheduled/managed automatically.
- Every event is delivered to every applicable registered handler unless that registration explicitly declares a rate limit.
- PJB must not silently discard events because the event stream is busy.
- A script's event frames share one ordered, bounded outbound queue. If the bridge cannot accept a frame before its bounded capacity wait expires, PJB reports a bridge failure and shuts down that script rather than dropping an event and continuing with incomplete state. Delivery cannot be guaranteed after a bridge/process failure.

**Synchronous events and waiting**

Some Minecraft events require the server thread to wait for Python, for example when Python's response affects the immediate outcome of the event. These are synchronous from the server's perspective and may delay the main thread.

- A global configuration value sets the maximum time the server waits for Python during a synchronous event.
- `@event` can override that value for an individual handler/event registration.
- An override of `None` disables the timeout for that handler.
- When the timeout expires, the server stops waiting and continues. It does **not** cancel or terminate the Python handler; that handler continues running.
- The timeout is therefore a limit on server-side waiting, not a Python execution deadline.
- Late handler work remains the developer's responsibility. The API must not imply that a timed-out handler was cancelled or that its eventual effects are rolled back.

Synchronous events retain the ability to return a timely decision to the server when required. Synchronous and asynchronous event frames use the same ordered writer; blocking behavior applies to waiting for a synchronous decision, not to delivery classification.

### 3.3 Commands

**Contract**

- A command is declared from a Python function rather than a Java-style command class or registration boilerplate.
- The function name supplies the default command name.
- Function parameters and annotations determine accepted arguments and their in-game types.
- The return annotation/signature determines how the result is interpreted where applicable.
- The docstring supplies the description; a decorator argument may override it.

The command parser and conversion errors should surface as useful Python-facing errors rather than exposing backend command API types.

### 3.4 Asynchronous operations

**Contract**

- Calling a bridge operation starts the operation immediately and returns an awaitable representing its eventual result or exception.
- The caller may await the result immediately, retain the awaitable and await it later, or intentionally discard it for fire-and-forget behavior.
- The awaitable represents the already-started operation; it is not merely a lazy coroutine that starts only when awaited.
- Failures are represented as Python exceptions.
- Expected platform-side failures should be converted into meaningful Python exceptions. Unexpected failures should retain diagnostic detail and be reported to Python; they should also be visible in server logs as appropriate.
- Routine fire-and-forget operations should not generate noisy logs solely because the result was not awaited. Unhandled failures must remain diagnosable.

Property reads are deliberately not part of this async model. They are synchronous and must return valid values.

### 3.5 Properties and state validity

**Contract**

A public property read returns a current, valid value synchronously. It never returns an awaitable and never knowingly returns a stale cache entry. This guarantee applies at the point of property access.

PJB may implement this contract using a Python-side state mirror, change notifications, invalidation, prefetching, or a synchronous fetch when required. The implementation is free to choose the mechanism, but not to weaken the observable guarantee.

A value copied or independently retained by user code is a snapshot. PJB does not promise that arbitrary copies or derived values mutate when the underlying game state changes. Reading the original property again must return valid current state.

**Ordering requirement**

When a state change and an event describing that change are observed by Python, the relevant invalidation/update must be applied before the corresponding handler can read the affected property. A handler must not see the event's new state paired with an old cached property value.

**Open design**

The implementation must define behavior for compound reads and mutable objects. In particular, it must decide which returned values are immutable snapshots, which are live PJB proxy objects, and how nested properties inherit the validity guarantee. A collection property must not silently expose stale members merely because the collection object itself is cached.

## 4. State synchronization and prefetch

### 4.1 Coherent Python-side state

PJB should keep frequently used state close to Python to avoid a bridge round trip for every property access. The authoritative state remains the Minecraft server/client runtime. Change notifications keep the Python-side mirror coherent.

A property getter must verify validity before returning. If its cached value is dirty or absent, it must obtain the current value through the bridge or another correct synchronization path. Prefetching is an optimization, never a correctness requirement.

### 4.2 Per-handler prefetch model

Each event handler has a prefetch configuration.

- PJB provides a default prefetch map for each handler/event type.
- Developers can add entries to, or remove entries from, that map.
- Every access increments the access count for that piece of state under the active handler.
- PJB tracks these counts independently for each handler.
- Access counts inform which values are most useful to prefetch for that handler.
- Before handler execution, PJB uses available bridge time to prefetch the highest-priority values within the prefetch budget.
- The budget represents available/free time on the bridge for prefetch work; it must not be interpreted as permission to return stale data.
- If a value was not prefetched, or the budget was exhausted, a subsequent property read still returns a valid value through the regular property path.

The planner should adapt to observed access patterns rather than requiring developers to manually enumerate every read. Explicit overrides remain available for predictable workloads.

**Open design**

The exact budget estimator and priority formula are implementation details to be established through measurement. The initial implementation should define count lifetime, decay/reset behavior, fetch-cost estimation, and whether prefetch work is performed before dispatch or opportunistically during idle bridge time. No adaptive heuristic may change property correctness or event delivery guarantees.

## 5. Minecraft tick lifecycle

**Contract**

- PJB exposes tick scheduling through its own API and public enum value(s) representing the actual vanilla tick phases.
- Coverage must be complete: do not expose only convenient milestones such as `PRE_TICK`, `POST_WORLD`, and `POST_TICK` while omitting real vanilla phases.
- Preserve the hierarchy of the lifecycle. Server-wide phases and per-dimension phases are distinct scopes; per-dimension phases occur inside the server's level-ticking phase.
- The public API must not require scripts to import Bukkit, Paper, or Spigot types.
- Scheduling behavior must document the phase in which callbacks run and the ordering guarantees that are genuinely provided.
- PJB must not invent phase names or imply timing guarantees unsupported by the underlying server lifecycle.

Vanilla does not provide a stable, public `TickPhase` enum that PJB can simply re-export. The inventory must be derived from the actual vanilla call structure and profiler boundaries for each supported game version. For orientation, the 26.3 server tick has server-wide sections for suspend flushing, command functions, clocks, time synchronization, levels, connections, players, debug/game tests/tickables, and chunk sending. Its per-dimension tick contains phases such as world border/weather, scheduled block and fluid ticks, raids, chunk source, block events, entities, block entities, entity management, and debug synchronization. The precise inventory and nesting are version-specific; this example is not a substitute for inspecting the target version. See [the server tick](https://minecraftdocs.dev/systems/server/server-tick) and [the level tick](https://minecraftdocs.dev/systems/server/server-level-tick), both documented against Minecraft 26.3.

**Open design**

The exact enum type layout and member names must be derived from the vanilla server lifecycle for the Minecraft versions PJB supports. Decide whether scope is represented by separate server/world enums or a single hierarchical phase type, while keeping every real phase addressable. Version-specific differences must be handled explicitly. Record the source of truth and compatibility policy alongside the implementation.

Execution-time budgets are not part of the current design. They would add complexity and cannot reliably preempt arbitrary Python work. Developers may schedule work across ticks where appropriate, but callbacks that promise per-tick execution must not be silently skipped to satisfy an arbitrary budget.

## 6. Server script lifecycle

### 6.1 Files and loading

- Server scripts are ordinary `.py` files under `scripts/` and execute at server startup.
- The module body running from top to bottom is the load operation; there is no separate script-load callback.
- `server_boot` represents full server startup, not the loading or reloading of an individual script.
- Shared Python code belongs in a common library directory such as `lib/`. Scripts should generally not import one another as peer modules.

### 6.2 Ownership and unloading

Every PJB-managed registration or ongoing operation created by a server script belongs to that script. This includes, at minimum, event handlers, commands, subscriptions, scheduled callbacks, and managed tasks.

Unloading a script removes/stops its PJB-managed work. After unload completes, that script must have no remaining PJB-managed execution or influence.

### 6.3 Failure and reload semantics

Loading is not transactional.

- Code executes in order and its ordinary side effects happen as it runs.
- If loading fails, PJB cleans up the script's PJB-managed registrations/work and leaves the script unloaded.
- External effects already performed—world changes, entity creation, messages sent, and similar actions—are not rolled back.
- Reload means unload followed by a fresh load.
- If the fresh load fails, the script remains unloaded.
- Reload does not repeat server lifecycle events such as `server_boot`.

## 7. Client scripts

### 7.1 Runtime and purpose

Client scripts are JavaScript or WebAssembly programs provided by the server and executed on the player's client. JavaScript is the host-facing integration layer; WebAssembly allows programs written in other languages to target the runtime. These are not Python scripts and do not share the server Python runtime.

A client script is best understood as a server-side feature extended onto the client: it lets logic run near client data and actions, within permissions granted to that server.

### 7.2 Registration and lifecycle

- Scripts may be distributed statically from `scripts/client/` or registered dynamically by server-side Python while the player is connected.
- Both registration paths are first-class.
- A registered script persists on the client across disconnects and reconnects until explicitly unregistered by the server or player.
- A script may be configured to start automatically or be started by another client script.
- **Stop** destroys the current execution state but preserves the registration, allowing a later fresh start.
- **Unregister** removes the registration and stored script identity; it must be registered again before it can run.
- Client script lifetime is independent of the Python script that registered it. Unloading that Python script does not implicitly unregister the client script.
- Client scripts share a common sandbox and may communicate with, start, or stop one another. A failure in one script must not stop unrelated scripts. Dependents may fail because of a dependency failure; dependency management is the script author's responsibility.

### 7.3 Content caching and updates

The client stores registered scripts and reusable resources locally. Content is identified by a hash.

- When requested content is already stored and its hash matches, the client reuses the local copy.
- If the hash differs or content is absent, the client fetches the updated content.
- A changed script takes effect on a later client rejoin; client scripts are not hot-reloaded in place.
- Resource assets are owned/registered by the server, while cached resource instances are stored and managed by the client.
- A server-provided TTL controls when the client revalidates a cached resource's hash.

### 7.4 Permissions

Permissions are granted by the player to a particular server, not globally to the client runtime.

- The server advertises its required permissions in the server-list ping response, before the player connects.
- The player may accept or deny the requested permissions. Denying them does not by itself prevent connection; the server may subsequently refuse or end the session if a permission is mandatory.
- Server-side Python or a client script may request additional permissions at runtime.
- A request asks only for permissions that are not already granted. It does not revoke or ungrant existing permissions.
- Each client script declares the capabilities it needs, but those capabilities are part of the server's permission set.

The exact permission identifiers, user-facing descriptions, and runtime enforcement points must be specified by the permission registry and sandbox implementation.

### 7.5 Server/client communication

Server-side Python may invoke exposed client capabilities directly. This is valid for general functionality, but latency-sensitive or repeated client-side logic should execute in a client script.

PJB provides a communication channel between the runtimes. Developers define message shapes and protocols for their feature. PJB should not force all communication into a universal RPC abstraction.

## 8. Performance requirements

Performance work must preserve the public contracts above.

- Prioritize high-frequency operations, event spikes, and multi-step request/response sequences where Python waits for Java before it can continue.
- Keep commonly accessed state coherent in Python and use invalidation to avoid repeated fetches.
- Use adaptive per-handler prefetch to move predictable reads out of the handler's critical path.
- Batch independent operations when doing so reduces dispatch overhead. Explicit batching, such as `server.frame()`, is appropriate when developers know a group of calls belongs together.
- Do not use timed batching in a way that changes the observable start/completion semantics of ordinary operations without documenting it.
- Measure Python execution, serialization, IPC, queue wait, server-thread dispatch, and actual Minecraft work separately before selecting optimizations.
- Shared memory, alternative transports, and other low-level optimizations are candidates for measurement, not requirements of the public API.
- Bulk data APIs, especially for chunk or block data, may be justified where per-value bridge calls are inherently too expensive.

No optimization may cause property getters to return stale data, silently drop events, or break explicit operation semantics.

## 9. Errors and diagnostics

Errors crossing the bridge become Python exceptions with useful context. Expected platform errors should have stable exception representations. Unexpected errors should preserve enough detail to diagnose the originating operation and server-side failure.

A discarded awaitable must not create routine noise, but an actual failed operation must remain observable through the configured diagnostics path. Script load failures should be attributed to the script and followed by ownership cleanup.

## 10. Open design register

The following decisions remain intentionally open rather than being inferred:

1. **Event dispatch mechanics:** exact queueing and transport strategy under load, especially mixed synchronous and asynchronous handlers.
2. **Prefetch algorithm:** count decay, cost model, budget estimation, and scheduling point.
3. **Nested value semantics:** proxy versus snapshot behavior for mutable objects and collections.
4. **Tick phase inventory:** exact vanilla phase list and supported-version mapping.
5. **Threading model:** precise Python execution concurrency and the guarantees around shared Python state.
6. **Permission registry:** canonical capability names, metadata, prompting, and enforcement details.
7. **Packaging metadata:** whether distributable script bundles need a manifest/frontmatter format.
8. **World generation API:** likely callback/decorator-oriented rather than a Python `yield` generator, but the public shape is not decided.

These open items do not weaken the settled contracts in this specification.
