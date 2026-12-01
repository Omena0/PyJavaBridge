
# TODO

## Python extension cleanup (separate commit/phase)

Current `src/main/resources/python/bridge/extensions/client_mod.py` is a large
mixed module. Refactor without changing its public import surface:

- [ ] Split into a package:
      `client_mod/__init__.py`, `session.py`, `capabilities.py`, `scripts.py`,
      `audio.py`, `ui.py`, `validation.py`, `events.py`, `transport.py`.
- [ ] Full re-resign. This branch adds first real client mod features, first
      impl was almost nonfunctional. We dont need compatibility here.
      Just make sure to update documentation to match.
- [ ] Move the capability allowlist/validation into one module and generate the
      registry list from a shared manifest or keep a single reviewed constant.
- [ ] Replace ad-hoc dicts with typed result wrappers/dataclasses where it does
      not break user code.
- [ ] Make timeout defaults/units consistent; validate every public argument.
- [ ] Remove dead aliases/duplicated wrappers and document each public method.
- [ ] Add unit tests for validation, result/error conversion, script metadata,
      audio chunking, and session availability.
- [ ] Keep the Python↔Java `ClientModChannelBridge` method names/semantics; only
      the transport implementation below that layer changes.
