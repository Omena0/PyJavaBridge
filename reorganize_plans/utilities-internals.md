# Section: utilities and internals

## Utilities (`api.py`, `wrappers.py`, `docs/src/utilities/`)

- `raycast(...)`: result-returning. Now a plain `async def` (`8fad148`); call sites already `await` it.
- `get_scripts()`: now an `async def` returning `list[str]` (`8fad148`).
- `print`, `script_send`, `on_script_message`: sync, fire-and-forget actions and handlers. Unchanged.
- `Reflect.clazz(name)` (`wrappers.py`): awaitable lookup, matches `docs/src/utilities/reflect.md`.
- `chat`: documented in `docs/src/utilities/chat.md`; keep the await rule (results awaitable, sends fire-and-forget).

## Internals (`docs/src/internals/*.md`)

- `bridge`, `events_internal`, `execution`, `serialization`, `lifecycle`, `debugging` document the runtime, not public calls. They are reference pages, so the API rules apply only where they show user code.
- Work item: check their `python` examples for `await` on fire-and-forget calls and for setter `await`s, using the same rule as the other sections.
