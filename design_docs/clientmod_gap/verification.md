# Test coverage and implementation order

> **Scope:** The test gaps, ordered implementation checklist, completed Python package refactor, and historical gap notes.

This page is part of the [PJBClient target-to-implementation gap](../CLIENTMOD_GAP.md). The public API remains defined by `docs/src/client/`; these notes track what the current source still needs to do.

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
