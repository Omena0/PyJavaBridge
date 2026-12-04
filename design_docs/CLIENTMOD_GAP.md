# PJBClient target-to-implementation gap

> **Purpose:** This is the implementation checklist for bringing the current client integration into line with the target behavior documented under `docs/src/client/`.
>
> The public documentation describes the target contract. It is not a snapshot of the current code. Do not weaken the documentation to match an incomplete implementation; implement the target or record a deliberate specification change here first.

## Audit basis

The source comparison for this document used:

- PyJavaBridge server repository, `main` at `c8bba5839261ca27416ad82633a5a5b42d67fff7`.
- PJBClient repository, `main` at `85aa28b250b65dbd4bfe9d6ecb16ee801964e839`.
- The Python client package under `src/main/resources/python/bridge/client_mod/`.
- Server-side client adapter and TCP protocol under `src/main/java/com/pyjavabridge/client/`.
- PJBClient Fabric source, sandbox wrapper, runtime, capabilities, and unit/integration tests.

This is a source audit, not a claim that every integration test was run during the documentation change.

## Scope and status

| Area | Current status |
| --- | --- |
| Python client package split | Completed; not an outstanding task |
| Dynamic script registration | Partially implemented |
| Static `scripts/client/` registration | Missing |
| Script stop | Present, but cleanup is incomplete |
| Script unregister and removal propagation | Missing |
| Per-server client script cache | Partially implemented |
| Shared client sandbox | Does not match the target architecture |
| JavaScript capability surface | Broadly present, but wrapper and capability behavior is inconsistent |
| WebAssembly execution | Present; distribution and caching are incomplete |
| Permission consent | Present; grant semantics and revocation need work |
| Resource caching | Present; invalidation and TTL semantics are incomplete |
| Custom client/server messages | Present; request correlation and lifecycle need work |
| Microphone capture | Implemented at a basic level |
| Audio stream playback | Not wired into the live runtime |
| Voice relay | Python routing and capability shells exist; end-to-end playback is blocked by audio playback |
| UI and menus | Partial; wrapper and handler shapes disagree |
| Server-list status | Substantially present |

Status descriptions below distinguish code that exists from behavior that satisfies the target contract. The existence of a Java method, API wrapper, or integration test is not by itself proof that the full feature works.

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

## 4. Permissions and capability enforcement

### 4.1 Additive grant semantics

**Target:** Runtime permission requests are additive. A request asks for missing capabilities and must not silently revoke permissions already granted by the player.

**Current:** `ClientPacketRouter.handlePermissionRequest()` calls `PermissionManager.setGrantedCapabilities(requested)` when remembered grants satisfy a request and when the player accepts the prompt. `PermissionManager.setGrantedCapabilities()` clears the current set before inserting the requested list. A later narrower request can therefore replace previously active grants instead of adding to them.

**Work:**

- Change the client permission update path to apply only the accepted additions.
- Keep an explicit replacement operation only for a complete authoritative grant snapshot.
- Make revoke/forget operations explicit and separate from request acceptance.
- Ensure the server and client agree on the effective grant set.
- Add tests where a player accepts a second permission request and retains the first grant.

### 4.2 Consistent capability checks

**Target:** Every capability is checked at the host boundary, using one consistent permission rule for direct calls, JavaScript calls, and WebAssembly calls. A convenience wrapper cannot bypass or reinterpret the permission.

**Current:** `CapabilityRegistry.invoke()` checks the exact capability name. `SandboxManager.invokeOp()` also has a prefix/group fallback for some operations. The two checks can disagree: a call accepted by the outer check may still fail the exact registry check. Dynamic player-field permissions and menu permissions also use special prefixes.

**Work:**

- Define exact permission matching and any supported prefix semantics in one registry.
- Apply the same rule to the Python validation list and client host enforcement.
- Make read and write permissions distinct.
- Ensure every capability exposed by the JavaScript wrapper is registered and permissioned.
- Ensure every allowed capability has a denied-path test.
- Do not rely on a client script's declaration as the enforcement decision.

### 4.3 Revocation and resource invalidation

**Target:** Revocation takes effect at the host boundary. Active resources that depend on the revoked capability are stopped or invalidated.

**Current:** The client has a persisted permission store and a runtime permission manager, but the complete relationship between remembered grants, active session grants, permission changes, and resource cleanup is not one coherent lifecycle path.

**Work:**

- Define the authoritative active grant snapshot for the current server.
- Apply explicit revocation to that snapshot.
- Notify affected script executions.
- Stop resources whose authorization was revoked.
- Reject future calls immediately.
- Test revocation while microphone capture, input subscriptions, UI, and other long-lived resources are active.

## 5. Capability wrappers and API completeness

### 5.1 Registry/wrapper parity

**Target:** The public JavaScript API, WebAssembly host API, capability registry, and Python API describe the same operations and semantics.

**Current:** There is a large capability registry, but wrapper behavior is not consistently aligned with capability argument requirements. Examples include:

- The JavaScript `voice.subscribe` and `voice.unsubscribe` wrappers send empty argument maps, while the capability handler requires a source player or stream identity.
- The microphone level wrapper does not consistently pass the stream identity required by the capability.
- The JavaScript command unregister wrapper is currently empty.
- Menu helper operations and the underlying UI capability handler use different request shapes.

**Work:**

- Generate or validate wrapper methods against a reviewed capability manifest.
- Verify required arguments and return shapes for every wrapper.
- Remove aliases that do not have a supported behavior.
- Keep the WebAssembly host dispatching into the same validated registry.
- Add an automated parity test across the Python allowlist, client registry, JavaScript wrapper, and WebAssembly host.

### 5.2 Event catalogue

**Target:** Documented client events are actually dispatched with stable payloads and cleaned up with their owning subscription. High-frequency handlers must not be silently dropped.

**Current:** The JavaScript wrapper provides local `on` and `off` handlers and emits a tick from its host tick function. Several event sources are wired, including chat, command, keyboard, mouse, and custom data. A render-frame event matching the target documentation was not found in the audited dispatch path.

**Work:**

- Reconcile the documented event catalogue with actual dispatch sources.
- Implement or remove the frame event from the contract deliberately.
- Define event payload schemas.
- Track subscription ownership and clean up on stop/revoke.
- Verify ordering and delivery behavior under load.
- Test that an exception in one handler does not prevent unrelated handlers or scripts from receiving the event.

### 5.3 Direct sandbox host operations

**Target:** Every operation accepted by the Python capability validator and
the JavaScript wrapper has one documented permission, an explicit argument
contract, and a tested host implementation. Not every operation must route
through `CapabilityRegistry`; dedicated sandbox handlers are acceptable as
long as they enforce the same permission semantics.

**Current:** The Python `KNOWN_CAPABILITIES` list includes direct host
operations for `logger.*`, `player.*`, `inventory.*`, `storage.*`,
`menu.*`, and `server.request`. `SandboxManager.invokeOp()` dispatches
these before reaching `CapabilityRegistry.invoke()`. The capability
documentation previously described the general categories but omitted
several of these exact names and the menu component aliases.

**Work:**

- Keep the Python capability allowlist, JavaScript wrappers, direct host
  handlers, and public capability reference synchronized.
- Document script storage, request-data lookup, player field reads/writes,
  and menu component operations as host capabilities.
- Preserve one grant decision regardless of whether an operation uses the
  explicit registry or a dedicated host handler.
- Add allow/deny tests for every direct host operation.

**Specific implementation defect — `inventory.set`:** The current direct
host handler checks `inventory.set` permission but returns an `ok` result
without changing any slot. This is a false-success API and must be fixed
before the operation is considered implemented. Until then, scripts must not
treat the returned success as evidence that the local inventory changed.

## 6. UI and rendering

### 6.1 Menu API and component creation

**Target:** UI surfaces have one coherent create/add/open/close/destroy model. A menu component is added to its owning surface and events identify the component and resulting value.

**Current:** The primary `ui.create` capability reads a `components` list and creates a menu plus those components. The legacy script menu helper sends `menu.add` with a `menu`, `type`, and nested `props` shape; the sandbox manager routes that through `ui.create`, whose implementation expects a different shape. The two paths are not a coherent component API.

**Work:**

- Choose one public UI creation/addition contract consistent with the target docs.
- Ensure adding a component modifies the intended menu rather than creating a second surface.
- Return stable menu and component handles.
- Define click/change payloads for all interactive component types.
- Implement open/close/destroy and modal mouse-capture restoration consistently.
- Add functional tests for every component type and for cleanup after stop.

### 6.2 Rendering resource ownership

**Target:** Drawing components, texture objects, and animations have explicit identities and are removed with their owning execution.

**Current:** The renderer consumes runtime maps for primitives, text, images, menus, and animations. Disconnect clears many maps, but a normal script stop does not comprehensively clear the owning handles.

**Work:**

- Attach ownership metadata to each render resource.
- Validate and invalidate handles on update/remove.
- Ensure texture destruction does not leave components referencing freed textures.
- Clamp/validate geometry before it enters the render path.
- Test repeated creation and cleanup, including invalid or stale handles.

## 7. Audio and voice

### 7.1 Microphone capture

**Target:** Microphone capture requires explicit permission, exposes state, supports mute and stop, and sends chunks only while authorized and unmuted.

**Current:** The client has an active `MicManager` with Java Sound capture, mute state, level subscribers, and basic RMS-based VAD. The Python microphone namespace and capability registrations are present. This is not a stub, despite older gap notes that described microphone/voice as stubs.

**Remaining work:**

- Verify end-to-end capture on supported operating systems and device configurations.
- Ensure capture stops on permission revoke, execution stop, disconnect, and unregister.
- Ensure microphone UI clearly reports active capture and mute.
- Verify chunk format, sequencing, and queue bounds.
- Add tests for device failure and cleanup.

### 7.2 Audio stream playback

**Target:** The client receives PCM chunks, plays them on the requested stream, supports pause/resume/volume, and releases playback resources on stop.

**Current:** `AudioPlaybackManager` implements a playback worker and bounded chunk queue, but the live `ClientRuntime` stream methods currently return success without delegating to that manager. Its `pushAudioStreamChunk()` method is a no-op. The custom audio receive path routes chunks into this no-op method.

**Work:**

- Wire the live runtime's start/stop/volume/pause/resume calls to the playback manager.
- Route received PCM chunks to the matching active stream.
- Make stream creation failures visible; do not report success for a no-op.
- Define chunk format, sample validation, queue backpressure, and stream cleanup.
- Test real end-to-end playback with generated PCM, pause/resume, volume, queue overflow, and shutdown.

### 7.3 Voice relay

**Target:** Python routes authorized speaker audio to listeners; listener clients play the relayed stream. Both sides have independent permission and cleanup rules.

**Current:** The Python `Voice` helper registers relay listeners and forwards base64 microphone chunks. The client voice capability creates/stops a local audio stream, but actual playback is blocked by the no-op runtime audio path. Current voice integration probes do not prove audible end-to-end playback.

**Work:**

- Complete audio stream playback first.
- Add explicit speaker/listener authorization and routing policy.
- Ensure listener cleanup on disconnect, stop, permission revoke, and route removal.
- Verify speaker mute and stop propagate to the relay.
- Add a real end-to-end voice test rather than checking only a probe marker.

## 8. Resources and storage

### 8.1 Resource TTL and deletion

**Target:** Resource content is cached by server and name, keyed by hash. A server-provided TTL controls revalidation. Unregistered resources are removed from future synchronization and stale cache data is not treated as currently available.

**Current:** The client has a per-server resource cache and compares hashes in a received resource manifest. The audited manifest does not carry a complete resource revalidation TTL, and there is no full stale-resource removal path when a resource disappears from a later manifest.

**Work:**

- Carry and honor the resource TTL contract from the server.
- Revalidate changed/expired resource identities.
- Reconcile removed resource names.
- Ensure stale data is not returned by `resources.fetch` after unregister.
- Add cache hit, miss, expiry, update, and removal tests.

### 8.2 Script storage and preferences

**Target:** Script storage is isolated by server and script identity. Client preferences are a distinct user-facing store. Neither surface is an arbitrary filesystem interface.

**Current:** The sandbox host stores script data in a per-script JSON file beneath the client run directory, while the Python/client preference capability is a separate capability handler. The storage implementation needs to be reconciled with server scoping, script renames, schema migration, and unregister cleanup.

**Work:**

- Ensure storage is namespaced by server and script identity.
- Define what happens to private storage on unregister.
- Ensure script names cannot collide after filename sanitization.
- Make writes atomic and failures observable.
- Define preference scope and keep it separate from script-private state.

## 9. Request data and custom messaging

### 9.1 Custom client data

**Target:** Client-to-server messages are delivered to Python handlers with channel, payload, and sender identity. Server-to-client messages are addressed to the intended player session.

**Current:** The client capability registry contains `network.custom.send`; the server bridge routes ordinary custom data to the Python client-mod event. The Python `EventHub.on_data` adapter parses channel, payload, and sender.

**Remaining work:**

- Verify payload schema, sender identity, and channel handling on both transports.
- Enforce payload size and rate limits consistently.
- Define ordering and reliability for each message class.
- Keep custom messages separate from PJB capability RPCs.

### 9.2 Request-data correlation

**Target:** A client request by key resolves to the response for that exact key/request. Multiple concurrent requests must not resolve one another's futures.

**Current:** The server registry supports setting/removing keyed values and the server adapter responds to a `request_key`. The client sandbox request helper stores a future under a key combined with a local timestamp, while its response resolver completes the first pending future rather than matching the response's request key. This is not safe for concurrent requests.

**Work:**

- Correlate each request with a stable request ID and key.
- Resolve only the matching pending future.
- Reject duplicate or unknown responses predictably.
- Remove timed-out pending entries.
- Test concurrent requests, repeated keys, timeout, disconnect, and out-of-order responses.

## 10. Server/client protocol and availability

The server and client use a dedicated client-mod protocol separate from the Python process pipe. The server source has protocol framing, TCP session binding, status probing, and per-player session state. The client source has a TCP transport and a fallback path.

The public client docs intentionally do not make packet numbers, framing bytes, or the current socket architecture part of the script API. Transport changes must preserve the logical registration, permission, and application-message contracts.

Before changing wire behavior, coordinate the server and PJBClient repositories and run the cross-repository integration suite. Treat a connected TCP socket as transport state, not as proof that a script has permission or that its execution is ready.

## 11. Test coverage gaps

The client repository has a broad set of integration test classes, plus unit tests for codecs, caches, capability arguments, and microphone configuration. Their existence does not prove every target behavior.

In particular:

- The microphone/voice integration probes currently check probe output markers; they do not demonstrate real microphone capture and audible relay playback.
- Audio stream tests need to prove that PCM reaches an actual playback path. The current live runtime no-op methods can otherwise return success without sound.
- There is no complete unregister/reconciliation test matrix.
- Additive permission grants and active permission revocation need explicit behavioral tests.
- Static script discovery and registration need tests.
- Stop cleanup needs leak tests for UI, drawing, textures, animations, keybinds, and audio.
- Request-data tests must include concurrent and out-of-order responses.
- WASM tests need content-cache and reconnect coverage, not only module invocation.
- UI tests must exercise the same wrapper shape client scripts use.

The Paper + Fabric integration task should remain the final validation path for changes that cross both repositories.

## 12. Implementation order

The following order follows dependencies in the target design; it does not introduce new public design choices.

### P0 — Correctness and lifecycle

- [ ] Make permission grants additive and define explicit replacement/revocation paths.
- [ ] Implement one registration model for static and dynamic scripts.
- [ ] Implement explicit unregister and client manifest reconciliation.
- [ ] Implement execution-owned resource cleanup for stop, failure, unregister, disconnect, and revocation.
- [ ] Make the client script cache correctly store and identify WebAssembly binaries.
- [ ] Wire audio stream playback into the live client runtime.
- [ ] Make request-data responses resolve by matching request identity.
- [ ] Align UI menu/component wrapper shapes and behavior.

### P1 — Complete target behavior

- [ ] Reconcile the per-script process implementation with the shared sandbox target.
- [ ] Unify capability validation and enforcement across Python, JavaScript, and WebAssembly.
- [ ] Complete resource TTL, update, and deletion reconciliation.
- [ ] Implement keybind/command unregister and subscription ownership.
- [ ] Complete and verify the documented event catalogue.
- [ ] Complete voice routing authorization and end-to-end playback.
- [ ] Define script-storage namespace, migration, and unregister retention behavior.

### P2 — Regression and operational coverage

- [ ] Add end-to-end tests for all lifecycle transitions.
- [ ] Add explicit allow/deny/revoke tests for every capability group.
- [ ] Test malformed and oversized messages across both transports.
- [ ] Test sandbox limits, long-running scripts, and host-call failure.
- [ ] Test cache behavior across reconnect, server change, source update, and unregister.
- [ ] Keep capability manifest, wrappers, docs, and tests synchronized.

## 13. Completed Python package refactor

`design_docs/python_client_mod_todo.md` is considered completed. The current
Python implementation is already a package under
`src/main/resources/python/bridge/client_mod/`, with separate modules for
sessions, registries, capabilities, errors, events, audio, UI, permissions,
storage/preferences, and transport.

Do not re-open that refactor as an outstanding task. Fix the specific missing
public semantics listed above (for example, global script unregister) without
repeating the completed package split.

## 14. Older gap notes

`design_docs/MISSING_CLIENTMOD.txt` predates the source audit recorded here.
In particular, its description of microphone and voice support as stubs is
not an accurate description of the current source: microphone capture and
Python relay paths exist. Use this file as historical context only; this
`CLIENTMOD_GAP.md` is the current implementation checklist.
