---
title: OfflinePlayer
subtitle: Online and offline player account information
---

# OfflinePlayer

`OfflinePlayer` resolves a player account by UUID or name, whether or not that player is currently online.

## Constructor

```python
account = OfflinePlayer(uuid="550e8400-e29b-41d4-a716-446655440000")
account = OfflinePlayer(name="Steve")
```

Provide exactly one of `uuid` or `name`. Invalid UUIDs and empty names raise `ValueError`.

## Properties

| Property | Type | Description |
| --- | --- | --- |
| `name` | `str \| None` | Known player name, if available. |
| `uuid` | `str` | Player UUID. |
| `is_online` | `bool` | Whether the player is currently online. |
| `has_played_before` | `bool` | Whether the player has joined this server before. |
| `first_played` | `int` | First-played timestamp in Unix milliseconds, or `0` if unknown. |
| `last_played` | `int` | Last-played timestamp in Unix milliseconds, or `0` if unknown. |
| `is_op` | `bool` | Whether the account is an operator. |
| `is_whitelisted` | `bool` | Whether the account is whitelisted. |
| `is_banned` | `bool` | Whether the account is banned. |

These are synchronous reads. Use `Player` for operations that require the player to be online.

```python
account = OfflinePlayer(name="Steve")
if account.is_online:
    player = Player(uuid=account.uuid)
```
