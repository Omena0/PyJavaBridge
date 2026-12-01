# Section: packaging

Status: Done.

- `src/main/resources/python/bridge/MANIFEST` lists the package files.
- `bridge/__init__.py` injects the connection into `bridge.extensions.client_mod._runtime`.
- `bridge/extensions/__init__.py` exports `ClientMod` and `ClientSession`. The old `client_mod` alias is removed because it shadowed the package name.
- `client_mod.py` and `client_mod.pyi` are removed. `bridge/extensions/__init__.pyi` re-exports from the package.
- `copyBridgePython` copies the whole `bridge` directory, so the package ships without build changes.
- `pyrightconfig.json`: `strict` for the package, `pythonVersion` 3.12.
