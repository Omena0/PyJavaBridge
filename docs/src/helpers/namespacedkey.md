---
title: NamespacedKey
subtitle: Typed Bukkit namespaced identifiers
---

# NamespacedKey

`NamespacedKey` is an immutable value object for identifiers with an explicit namespace and key. It is accepted by the persistent-data helpers and can be passed to bridge methods that accept Bukkit `NamespacedKey` parameters.

## Creating keys

```python
from bridge import NamespacedKey

owner_key = NamespacedKey("my_plugin", "owner")
stage_key = NamespacedKey.from_string("my_plugin:quest/stage")
vanilla_key = NamespacedKey.minecraft("custom_name")
```

`NamespacedKey.from_string(value)` uses the `minecraft` namespace when `value` has no colon. Construct `NamespacedKey(namespace, key)` when the namespace must be explicit.

Both parts must be lowercase. Namespace characters are limited to letters, digits, `.`, `_`, and `-`; key characters additionally allow `/`. Invalid values raise `ValueError` during construction.

## Properties and conversion

- `namespace: str` — Namespace component.
- `key: str` — Key component.
- `str(value)` — Returns the canonical `namespace:key` representation.

Keys compare by namespace and key. They can also compare equal to a canonical or unqualified string; an unqualified string uses the `minecraft` namespace for this comparison.

## Persistent data

Player and block PDC helpers accept either a `NamespacedKey` or a string. A plain string remains a backward-compatible shorthand that is stored in this plugin's namespace. Use `NamespacedKey` when reading or writing keys from another namespace:

```python
from bridge import NamespacedKey

owner_key = NamespacedKey("my_plugin", "owner")
player.set_persistent_data(owner_key, player.name)
if player.has_persistent_data(owner_key):
    owner = player.persistent_data[str(owner_key)]
```

`player.persistent_data` and `block.persistent_data` return dictionaries whose keys are canonical `namespace:key` strings and whose values are strings. Existing string arguments to `set_persistent_data`, `remove_persistent_data`, and `has_persistent_data` continue to use the plugin namespace.
