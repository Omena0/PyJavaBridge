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
| `profile` | `PlayerProfile` | Paper profile associated with the account. |

These are synchronous reads. Use `Player` for operations that require the player to be online.

Use `await account.set_op(value)` and `await account.set_whitelisted(value)` to change operator and whitelist state.

## Statistics

Statistics can be read synchronously and changed asynchronously, whether the player is online or offline.

```python
blocks_mined = account.get_statistic("MINE_BLOCK", "STONE")
await account.increment_statistic("MINE_BLOCK", 1, "STONE")
await account.set_statistic("JUMP", 10)
```

`get_statistic` accepts a statistic name and an optional material or entity type name. `set_statistic`, `increment_statistic`, and `decrement_statistic` return awaitables.

## Persistent data

Offline accounts expose Paper's read-only persistent data view. Read typed values with `PDCType`; writes remain available through an online `Player`.

```python
key = NamespacedKey("my_plugin", "score")
score = account.get_persistent_data_value(key, PDCType.INTEGER)
if account.has_persistent_data_value(key, PDCType.INTEGER):
    print(score)
```

```python
account = OfflinePlayer(name="Steve")
if account.is_online:
    player = Player(uuid=account.uuid)
```
