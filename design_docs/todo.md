# PyJavaBridge Implementation TODO

This list turns the [design specification](design.md) into engineering work. Priorities describe dependency and importance, not delivery dates. Items marked **research** require measurement or source inspection before implementation.

## P0 — Preserve the public contracts

### API surface

- [ ] Audit the public `bridge` namespace and produce a curated `__all__` for `from bridge import *`.
- [ ] Move specialist functionality into focused modules and standardize `bridge.extensions` imports.
- [ ] Replace Java-shaped getters with Python properties throughout the public API.
- [ ] Add strict, complete typing for public classes, events, commands, callbacks, and generic containers.
- [ ] Ensure reflection-only functionality has a supported PJB abstraction before it is considered complete.

### Events and commands

- [ ] Replace the catch-all event model with event-specific classes and precise type annotations.
- [ ] Implement event discovery from handler function names and `@event` registration.
- [ ] Infer command names, accepted arguments, in-game argument types, and return handling from function signatures.
- [ ] Use function docstrings as command descriptions, with explicit decorator overrides.
- [ ] Make async event handling the default and ensure event tasks are managed by the owning script.
- [ ] Implement explicit per-handler rate limits; verify that no other code path silently drops events.
- [ ] Implement the global synchronous-event wait limit and per-handler override, including `None` to disable the timeout.
- [ ] Ensure timeout means “stop waiting on the server thread”, not “cancel the Python handler”. Test late completion and late bridge operations.
- [ ] **Research:** specify dispatch/queue behavior for event bursts and mixed sync/async events. Preserve delivery of every non-rate-limited event while respecting server-thread constraints.

### Valid state and cache coherence

- [ ] Inventory public state properties and classify their source, mutation paths, and freshness requirements.
- [ ] Design the Python-side state mirror and authoritative invalidation/update protocol.
- [ ] Apply invalidations or updates before dispatching the event that describes the corresponding state change.
- [ ] Make each getter check validity and synchronously resolve absent/dirty data before returning.
- [ ] Verify that nested properties and collection members cannot silently expose stale state.
- [ ] Define which returned objects are immutable snapshots and which are live PJB proxies.
- [ ] Test property reads before and after mutations from Python, server logic, events, and other players.

### Per-handler prefetch

- [ ] Add a default prefetch map for each event handler/event type.
- [ ] Add APIs to extend the defaults and remove unwanted entries.
- [ ] Track property/data access counts separately for each handler.
- [ ] **Research:** choose count lifetime/decay and a fetch-cost estimate for prioritization.
- [ ] Implement a prefetch planner that spends only the available bridge-time budget and fetches the highest-value entries first.
- [ ] Guarantee that an unprefetched or budget-deferred property still resolves correctly on access.
- [ ] Add diagnostics showing prefetch hits, misses, cost, and properties that are frequently fetched on demand.

### Tick lifecycle

- [ ] **Research:** enumerate the actual vanilla server-wide and per-dimension tick phases from every supported Minecraft server version, using vanilla lifecycle code and profiler boundaries as the source of truth.
- [ ] Preserve the hierarchy between server-wide phases and nested per-dimension phases.
- [ ] Define public PJB enum value(s) with one-to-one coverage so every real phase can be addressed; do not reduce the API to a few synthetic milestones.
- [ ] Implement phase-aware scheduling without exposing Bukkit/Paper types.
- [ ] Document and test callback order, repeat behavior, and guarantees at each phase.
- [ ] Establish how version-specific phase changes are represented without silently omitting phases.

### Script ownership and lifecycle

- [ ] Track every PJB-managed registration/task/callback created during a server script's execution under that script's identity.
- [ ] Ensure unload removes event handlers, commands, subscriptions, scheduled callbacks, and managed tasks.
- [ ] Ensure failed loads perform the same PJB-managed cleanup while leaving ordinary external side effects untouched.
- [ ] Implement reload strictly as unload followed by fresh execution; leave failed reloads unloaded.
- [ ] Keep `server_boot` tied to server startup, not individual script load/reload.
- [ ] Add lifecycle tests for load, unload, load failure, reload success, and reload failure.

### Client script lifecycle and permissions

- [ ] Finalize the client script registration record: identifier, content hash, source, startup mode, required capabilities, and metadata.
- [ ] Support static distribution from `scripts/client/` and dynamic registration from Python.
- [ ] Persist registrations across reconnects and revalidate content hashes before execution.
- [ ] Implement distinct stop and unregister operations.
- [ ] Keep client script lifetime independent from the Python script that registered it.
- [ ] Isolate script failures so unrelated client scripts continue running.
- [ ] Implement a per-server permission registry and advertise requirements in the server-list ping response.
- [ ] Implement runtime permission requests as additive requests for missing permissions only.
- [ ] Enforce permissions at the client API/sandbox boundary and define server behavior when mandatory permissions are denied.
- [ ] Implement resource caching with content hashes and server-provided revalidation TTL.
- [ ] Test that reconnect, stop, unregister, changed hashes, and permission changes follow the specified lifecycle.

## P1 — Improve throughput without weakening guarantees

### Batching and async operations

- [ ] Audit operation semantics: calls start immediately and return awaitables for their already-running result.
- [ ] Test awaiting immediately, awaiting later, discarding the awaitable, and observing expected/unexpected failures.
- [ ] Keep routine fire-and-forget operations quiet while ensuring real failures remain diagnosable.
- [ ] Document and test explicit batching through `server.frame()`.
- [ ] **Research:** measure whether any low-level output coalescing exists and distinguish it from logical request batching.
- [ ] Avoid automatic batching windows unless measurements demonstrate a benefit and ordering/completion semantics remain clear.

### Event and bridge performance

- [ ] **Research:** build focused benchmarks for high-frequency property reads, event bursts, and dependent request/response sequences.
- [ ] Instrument Python execution, serialization, IPC, queue wait, server-thread dispatch, and Minecraft operation time separately.
- [ ] Record event queue depth, handler latency, sync wait duration, timeout count, and events processed per tick.
- [ ] Reduce dispatch overhead without rate-limiting or dropping events by default.
- [ ] Evaluate grouping transport messages for bursts while still invoking every handler individually.
- [ ] **Research:** verify whether the current Java main-thread queue spin behavior improves chained calls, and do not confuse it with true message batching.

### Bulk data and client execution

- [ ] **Research:** identify workloads where repeated block/chunk property access dominates bridge cost.
- [ ] Design bulk chunk/block data APIs for local Python processing, potentially using palette-based representations.
- [ ] Evaluate which client capabilities should be direct Python calls versus client-script workflows.
- [ ] Provide examples for server/client messages with developer-defined payload formats.

## P2 — Explore after the core is reliable

- [ ] **Research:** benchmark shared-memory IPC against the current transport using representative payload sizes and call patterns.
- [ ] Evaluate world-generation APIs. Prefer callback/decorator-oriented stages if they fit the vanilla lifecycle better than a `yield`-based interface.
- [ ] Decide whether `.pjb` script bundles are needed and, if so, define manifest/metadata format.
- [ ] Consider semi-persistent client script data separately from registered scripts and cached resources; define update/unregister invalidation before implementing it.
- [ ] Add higher-level performance tooling only after the core instrumentation identifies actionable bottlenecks.

## Acceptance checks

- [ ] A typical script can use common APIs with minimal imports and no Java/Bukkit knowledge.
- [ ] Every public property returns current valid state synchronously.
- [ ] Event delivery is lossless unless the developer explicitly configures a rate limit.
- [ ] Synchronous-event timeout never falsely claims to cancel Python execution.
- [ ] Every supported vanilla tick phase is represented in the PJB API.
- [ ] Unloading a Python script removes all PJB-managed work it owns, but does not implicitly unregister client scripts.
- [ ] Client scripts persist and update according to their independent registration lifecycle.
- [ ] Optimizations do not weaken any of the contracts above.
