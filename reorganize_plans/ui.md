# Section: ui

Status: Done.

- `session.ui.confirm(title, message, *, remember_option, timeout)` returns `ConfirmResult(accepted, remember, timed_out)`.
- The prompt timeout defaults to `client.defaults.prompt_timeout`.

Files: `ui.py`.

Not done: other prompt types. The Java side exposes `ui.prompt.confirm`; the `ui.create`/`ui.open` menu API is sandbox-side (see `menus.md`).
