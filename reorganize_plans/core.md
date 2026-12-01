# Section: core

Status: Done.

- `client` (`ClientMod`) is the process-wide entry point.
- `client.session(player)` returns a `ClientSession`. It is the only per-player factory.
- `client.defaults` holds `timeout` (1.0 s), `prompt_timeout` (60 s), and `debug`.
- `client.describe()` returns a `ClientInfo` snapshot.
- Debug logs go to `bridge.client_mod`: one line per request and response, with a request id and latency.

Files: `manager.py`, `session.py`, `config.py`, `transport.py`.
