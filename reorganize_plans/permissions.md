# Section: permissions

Status: Done.

- `session.permissions.request(capabilities, *, reason, remember, timeout)` opens the consent prompt on the client.
- `session.permissions.current()` returns the granted capabilities as `list[str]`.
- `session.permissions.is_granted(capability)` checks one capability.
- `script.control.*` calls ask for consent automatically the first time.

Files: `permissions.py`, `transport.py` (`set_permissions`, `get_permissions`, `command`).

Not done: a revoke call. The Java side exposes only `setPermissions`; requesting an empty set is used in the probe.
