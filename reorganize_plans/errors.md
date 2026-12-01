# Section: errors

Status: Done.

- `ClientModError` derives from `bridge.errors.BridgeError`, so `except BridgeError` still catches client-mod failures.
- Subclasses: `SessionUnavailableError`, `ClientTimeoutError`, `InvalidArgumentError` (also a `ValueError`), `CapabilityError` (`capability`, `code`, `message`, `detail`), `PermissionDeniedError` (a `CapabilityError`).
- `session.try_call` returns `Ok(value)` or `Err(error)`.

Files: `errors.py`, `types.py`.
