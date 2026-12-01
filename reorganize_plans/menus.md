# Section: menus

Status: Deferred.

- The menu API (`menu.create`, `menu.open`, `menu.add_*`, `menu.close`) is listed in the capability registry as sandbox-only permissions.
- Needed: a typed menu builder that produces the component descriptors the client renders, with one method per component type and typed event callbacks.
- Blocked on: deciding whether the typed builder targets the client-side `ui.*` capabilities or only the sandbox.

Until then, use `session.call` with the menu capability names.
