# Section: tests-tooling

Status: Partial.

- Done: `tests/python_runtime/test_client_mod_api.py` (fake connection): response unwrapping, permission and capability errors, `try_call`, timeout conversion, capability validation, script consent, script registration, confirm, events, MOTD validation. 52 Python tests pass.
- Done: strict pyright on the package (0 errors).
- Done: the Paper-side integration probe (`tests/integration/fixtures/python/client_mod_probe.py`) is ported. It keeps the legacy `{"status", "result" | "code"}` envelope so the Java assertions still match.
- Done: `gradle integrationTest` passes 39/39 with the display awake.
- Not done: a round-trip test per typed result against captured Java responses.
