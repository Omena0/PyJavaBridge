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

Provide a UUID, a name, or both. Invalid UUIDs and empty names raise `ValueError`.

## Properties

| Property | Type | Description |
| --- | --- | --- |
| `name` | `str \| None` | Profile name, if known. |
| `uuid` | `str \| None` | Profile UUID, if known. |
| `is_complete` | `bool` | Whether identity and texture data are complete. |

The wrapper currently exposes read-only profile identity. Texture and property management and profile mutation remain separate APIs.
