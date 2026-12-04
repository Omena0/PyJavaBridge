# Registration, execution, and cleanup gaps

> **Scope:** Static/dynamic registration, cache reconciliation, sandbox architecture, stop/unregister semantics, and resource ownership.

This page is part of the [PJBClient target-to-implementation gap](../CLIENTMOD_GAP.md). The public API remains defined by `docs/src/client/`; these notes track what the current source still needs to do.

## 1. Script registration and lifecycle

### 1.1 Static registration from `scripts/client/`

**Target:** Static files under `plugins/PyJavaBridge/scripts/client/` and scripts registered dynamically by Python are first-class sources for one server-owned registration model. They share naming, metadata, capability, caching, startup, stop, and unregister semantics.

**Current:** The plugin creates the client scripts directory, but the client registry path audited here is dynamic. `bridge.client_mod.registry.ScriptRegistry.register()` calls `registerGlobalScript`; `ClientModChannelBridge` owns the in-memory `registeredScripts` map and sends its contents to clients. No loader that discovers files in `scripts/client/` and inserts them into this same registry was found.

**Work:**

- Discover the supported static script formats under `scripts/client/`.
- Define how a static script's name, format, metadata, startup mode, and capabilities are expressed.
- Feed static and dynamic entries into one registry, not two execution systems.
- Define duplicate-name behavior when a static script and a dynamic registration collide.
- Detect additions, changes, and removals using the server script lifecycle.
- Test static registration before join and while clients are already connected.

### 1.2 Explicit unregister

**Target:** Unregistering removes a registration from the server registry and the client's durable registration/cache. A later join must not restore it. This is separate from stopping an execution.

**Current:** The Python `ScriptRegistry` exposes `register()` but no global `unregister()`. `ClientModFacade` and `ClientModChannelBridge` expose global script registration and status-script removal, but no equivalent global script removal path. PJBClient registers `script.control.start`, `script.control.stop`, and `script.control.reload`; there is no script-unregister capability in the client registry.

**Work:**

- Add an explicit server registry removal operation for ordinary client scripts.
- Add a removal/update message so connected clients can reconcile the registration immediately or at the next defined synchronization point.
- Remove the client-side registration and content-cache identity for that server and script.
- Stop the script and release all execution-owned resources before deleting its registration.
- Keep status advertisement removal separate from full script unregister.
- Test unregister while running, while stopped, while disconnected, and before the next join.

Do not implement unregister as a disguised stop. A stopped script remains a registered feature and is expected to be startable later.

### 1.3 Manifest reconciliation and stale entries

**Target:** The client registration set must converge to the server's current registration set while retaining registrations according to the agreed independent-lifetime rules. Removed entries must not remain executable or be restored from stale cache state.

**Current:** `ClientPacketRouter.handleScriptManifest()` iterates the manifest, compares hashes, and requests missing source. The local `ClientScriptCache` provides per-server `get()` and `put()`, but no removal or manifest reconciliation operation. The manifest handler does not process registrations absent from the current manifest.

**Work:**

- Define the reconciliation rule for server-owned registrations versus player-owned/unregistered registrations.
- Track which names are present in each server manifest.
- Remove or mark stale only the entries the protocol says the server no longer owns.
- Preserve the explicit unregister semantics across reconnects.
- Ensure a failed or partial manifest transfer cannot delete valid local registrations.
- Add tests for empty manifests, removed names, changed names, partial transfers, and reconnects.

### 1.4 Updates and active executions

**Target:** A changed source hash is fetched and applied on a later client rejoin. A running script is not hot-swapped in place. Stop/start restarts the currently registered revision.

**Current:** The server sends a hash manifest and omits source from the manifest. PJBClient reuses a matching cached source or requests changed content. The exact update boundary is not consistently enforced when a same-name registration is received while an execution already exists: `SandboxManager.create()` replaces the registration map entry, while `start()` refuses to start when a process for that name is already present.

**Work:**

- Make the target rejoin boundary explicit in the client registry state machine.
- Do not replace the source backing an active execution.
- Store the pending revision separately from the active execution's revision.
- Apply the new revision at the next permitted lifecycle boundary.
- Report source identity and running identity separately in diagnostics.

### 1.5 Python module lifetime

**Target:** Client registrations are owned by the client registry and are independent of the Python module that registered them. Reloading or stopping that Python module must not unregister those scripts.

**Current:** The server-side global registration map is separate from Python module state, which is the right direction. Keep this behavior while adding static registration, unregister, and reconciliation. The completed Python package split is not a reason to tie registration ownership to the Python module.

## 2. Client execution and sandbox

### 2.1 Shared sandbox target

**Target:** Client scripts use a common PJB sandbox and host interface. Each registration still has its own execution identity, owned state, and failure lifecycle. The target is not a collection of unrelated client mods or an API exposing private runtime objects.

**Current:** `SandboxManager.start()` creates a new `SandboxProcess` for each script. Each process launches a separate Java host process and its own Javet V8 runtime. The host loads SES and creates a compartment for script execution. This gives per-script process isolation rather than the shared sandbox model described by the design specification.

**Work:**

- Align the runtime architecture with the shared-sandbox contract in `design_docs/design.md`.
- Preserve per-script identity and failure attribution inside the shared host.
- Keep script globals and private storage isolated unless a documented PJB API shares data.
- Keep capability checks and event semantics identical for JavaScript and WebAssembly.
- Do not expose process IDs, Java runtime objects, or internal manager references as public script APIs.

The implementation choice must follow the design specification. This document does not prescribe an alternative sandbox architecture.

### 2.2 Execution limits and blocking host calls

**Target:** The sandbox must bound resource use and must not allow one script's failure or unbounded work to terminate unrelated scripts. The public API must not promise a hard CPU quota unless the selected runtime can enforce it.

**Current:** The JavaScript wrapper calls the host synchronously. `Stdio.send()` waits synchronously for a response, with a 30-second wait. `SandboxHost.mainLoop()` uses a heartbeat and the parent process has a watchdog that destroys a host after heartbeat loss. That watchdog is a liveness fallback, not deterministic instruction-level preemption or a complete CPU-time quota.

**Work:**

- Define bounded behavior for host calls, pending results, event queues, and script memory.
- Ensure a long-running script cannot block the host's event dispatch indefinitely.
- Surface resource-limit failures to the owning script.
- Keep numeric ceilings as implementation/configuration details until they are reliably enforced across supported platforms.
- Test runaway scripts, repeated host calls, large results, and backpressure.

### 2.3 WebAssembly distribution and cache

**Target:** WebAssembly is a first-class client script format. It shares script registration, content identity, permissions, lifecycle, and host capability semantics with JavaScript.

**Current:** PJBClient runs WebAssembly through the JavaScript wrapper's `WebAssembly` support in V8. However, the persistent `ClientScriptCache.Entry` stores a string source field. The registration handler can decode a base64 module into `wasmBytes` and clear the source field before writing the cache entry; the cache then hashes/stores the string source rather than a canonical binary content representation.

**Work:**

- Store WebAssembly modules as binary content or a canonical encoded representation.
- Hash the exact module bytes, not a nullable source field.
- Fetch and cache WASM content using the same missing/changed hash rules as JavaScript.
- Reconcile WASM removal and update behavior with the script registry lifecycle.
- Version the WebAssembly host ABI separately from capability semantics.
- Test cache hit, cache miss, changed binary, invalid binary, and reconnect.

The current sandbox wrapper exposes a host ABI for capability calls, result length/copy/free, logging, time, and randomness. Treat exact import signatures and memory details as ABI version details, not as permission differences.

## 3. Stop, unregister, and resource cleanup

### 3.1 Execution-owned resources

**Target:** Stopping a script destroys its execution state and releases its resources while preserving the registration. Unregister additionally removes the durable registration and content identity.

Execution-owned resources include event subscriptions, timers, keybind observers, drawing components, UI surfaces, textures, animations, microphone captures, and audio streams.

**Current:** `SandboxManager.stop()` stops/destroys the host process and marks the script as not running. It does not comprehensively release resources created in the external `ClientRuntime` maps. The runtime has cleanup paths on disconnect, but stop is not equivalent to a full resource-owner cleanup across those maps.

**Work:**

- Track every external host resource by owning script registration and execution identity.
- Add a single cleanup path used on stop, script failure, unregister, disconnect, and permission revocation.
- Remove draw components, UI, textures, animations, and keybind state owned by the stopped execution.
- Stop microphone capture and audio streams owned by the execution.
- Cancel pending host requests and event subscriptions.
- Make repeated cleanup idempotent and safe when a resource has already been removed.
- Add leak tests that start/stop the same script repeatedly and assert that resource counts return to baseline.

### 3.2 Keybind and handler cleanup

**Target:** Keybind registrations and event subscriptions belong to their script owner and are removed when that execution ends.

**Current:** The JavaScript command unregister wrapper is a no-op. Keybind unregister removes entries from runtime maps, but the implementation must also ensure the underlying Fabric key binding and its callbacks are no longer active. Local JavaScript handler arrays die with their host process, but subscriptions and client runtime observers can outlive that process.

**Work:**

- Implement the advertised unregister behavior for command and keybind wrappers.
- Track ownership of external input subscriptions.
- Ensure removing one script's binding does not remove another script's binding with a similar name.
- Test stop/restart, explicit unregister, and permission revocation.
