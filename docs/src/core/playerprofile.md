---
title: PlayerProfile
subtitle: Player identity and profile status
---

# PlayerProfile

`PlayerProfile` is returned by `OfflinePlayer.profile` and can be created with `server.create_profile`.

```python
by_name = await server.create_profile(name="Steve")
by_uuid = await server.create_profile(uuid="550e8400-e29b-41d4-a716-446655440000")
matched = await server.create_profile(uuid=by_uuid.uuid, name=by_name.name)
```

Provide a UUID, a name, or both. Invalid UUIDs and empty names raise `ValueError`. Use `set_name(name)` and `set_uuid(uuid)` to change a standalone profile's identity.

## Properties

| Property | Type | Description |
| --- | --- | --- |
| `name` | `str \| None` | Profile name, if known. |
| `uuid` | `str \| None` | Profile UUID, if known. |
| `is_complete` | `bool` | Whether identity and texture data are complete. |
| `properties` | `list[ProfileProperty]` | Properties attached to this profile. |
| `skin_url` | `str \| None` | Skin texture URL, if set. |
| `cape_url` | `str \| None` | Cape texture URL, if set. |
| `skin_model` | `str \| None` | Skin model (`CLASSIC` or `SLIM`). |
| `textures_are_signed` | `bool` | Whether texture properties are signed. |
| `texture_timestamp` | `int` | Texture timestamp in milliseconds. |
| `textures_are_empty` | `bool` | Whether no skin or cape is set. |

Use `has_property`, `set_property`, `remove_property`, and `clear_properties` to manage properties. `ProfileProperty` is an immutable value with `name`, `value`, and optional `signature`.

Use `set_skin(url, model="CLASSIC")`, `set_cape(url)`, and `clear_textures()` to update the profile. Texture URLs must use HTTP or HTTPS and include a host. Mutations are awaitable; reads are synchronous.
