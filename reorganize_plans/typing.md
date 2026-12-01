# Section: typing

Status: Done for the package.

- `pyrightconfig.json` sets `strict` for `src/main/resources/python/bridge/extensions/client_mod` and `pythonVersion` 3.12.
- Public names are fully annotated. Bridge values pass through `as_mapping`/`as_sequence` before use.
- `py.typed` marks the package. Hand-written client_mod stubs are removed.
- Generics: `ClientTask[T]`, `Event[T]`, `Result[T]`. `ParamSpec` types the `task` decorator.

Remaining: the `bridge/extensions/__init__.pyi` stub still describes other extensions by hand. That is outside this plan.
