# Permissions and capability gaps

> **Scope:** Grant semantics, revocation, capability validation, JavaScript/WASM parity, and direct sandbox host operations.

This page is part of the [PJBClient target-to-implementation gap](../CLIENTMOD_GAP.md). The public API remains defined by `docs/src/client/`; these notes track what the current source still needs to do.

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
