---
title: PlayerProfile
subtitle: Player identity and profile status
---

# PlayerProfile

`PlayerProfile` is the profile returned by `OfflinePlayer.profile`.

## Properties

| Property | Type | Description |
| --- | --- | --- |
| `name` | `str \| None` | Profile name, if known. |
| `uuid` | `str` | Profile UUID. |
| `is_complete` | `bool` | Whether identity and texture data are complete. |

This initial wrapper is read-only. Profile creation, texture and property management, and profile mutation are separate APIs.
