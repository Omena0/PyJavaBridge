# Storage, resources, and communication gaps

> **Scope:** Resource TTL and cache invalidation, script storage, custom messages, request correlation, and transport responsibilities.

This page is part of the [PJBClient target-to-implementation gap](../CLIENTMOD_GAP.md). The public API remains defined by `docs/src/client/`; these notes track what the current source still needs to do.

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

## Cross-cutting rule

Cache state, transport availability, and application authorization are separate facts. A cache hit does not grant permission; a connected socket does not prove a script is ready; and a decoded message is not authoritative game state. Keep those checks independent when implementing the fixes in this report.
