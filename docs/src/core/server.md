---
title: Server
subtitle: Global server API
---

# Server

The `server` object is a module-level global available in every script. It provides access to players, worlds, boss bars, and server-wide operations.

```python
from bridge import *
# `server` is available immediately
players = server.players
```

---

## Attributes

### players

- **Type:** `list[Player]`

All currently online players. This is a snapshot — the list is re-fetched each time you access it.

```python
for p in server.players:
    p.send_message("Hello everyone!")
```

### whitelist_enabled

- **Type:** `bool`

Whether players must be on the server whitelist to join.

### whitelisted_players

- **Type:** `list[OfflinePlayer]`

A fresh snapshot of accounts currently on the whitelist.

Use `await server.set_whitelist_enabled(enabled)` to enable or disable whitelist enforcement. Use
`account.set_whitelisted(enabled)` to add or remove a specific account.

### Ban management

Use the server methods to inspect and change profile or IP bans. Profile targets must be UUIDs and
IP targets must be literal IPv4 or IPv6 addresses. Ban entries are snapshots with
`target`, `created_at`, `expires_at`, `source`, and `reason`; timestamps are Unix milliseconds.
Pass `expires_at=None` for a permanent ban. Banning an online player does not disconnect them; call
`player.kick()` as well:

```python
entry = await server.ban(
    "203.0.113.10",
    reason="Temporary test ban",
    expires_at=1_900_000_000_000,
    source="my_script",
    ban_type="IP",
)
assert server.is_banned("203.0.113.10", "IP")
assert server.get_ban_entry("203.0.113.10", "IP") == entry
await server.pardon("203.0.113.10", "IP")
```

`ban_type` accepts `"PROFILE"` (the default) or `"IP"`. `ban_entries(ban_type)` returns a fresh
snapshot; `get_ban_entry(target, ban_type)` returns `None` when no entry matches.

### worlds

- **Type:** `list[World]`

All loaded worlds.

### name

- **Type:** `str`

The server name as configured in `server.properties`.

### version

- **Type:** `str`

The full server version string (e.g. `"git-Paper-123 (MC: 1.21.11)"`).

### motd

- **Type:** `str`

The server's Message of the Day.

### max_players

- **Type:** `int`

Maximum number of players allowed.

### tps

- **Type:** `list[float]`

Server TPS (ticks per second) values. Typically contains 1-minute, 5-minute, and 15-minute averages. A healthy server runs at 20 TPS.

### mspt

- **Type:** `float`

Milliseconds per tick. Lower is better. At 20 TPS, this should be ≤ 50ms.

### last_tick_time

- **Type:** `float`

Duration of the last tick in milliseconds.

### queue_len

- **Type:** `int`

Number of tasks currently in the main thread queue.

### boss_bars

- **Type:** `list[BossBar]`

All active boss bars on the server.

### plugin_manager

- **Type:** `PluginManager`

Typed lookup for installed plugins.

```python
manager = server.plugin_manager
plugin = manager.get_plugin("PyJavaBridge")
if plugin is not None and plugin.enabled:
    print(plugin.version, plugin.data_folder)
```

`manager.plugins` returns a snapshot of installed plugins. `get_plugin(name)`
uses the exact registered name and returns `None` when no plugin matches.
Each `Plugin` exposes `name`, `version`, `description`, `data_folder`, and its
current `enabled` state. The data folder is returned as an absolute path.

`manager.is_plugin_enabled(name)` checks the current enabled state by exact
plugin name. Plugins may be enabled or disabled with their typed `Plugin`
object or exact registered name. A missing name raises `ValueError`; Paper
failures are raised when the returned awaitable is awaited:

```python
plugin = manager.get_plugin("Example")
if plugin is not None:
    await manager.disable_plugin(plugin)
    await manager.enable_plugin("Example")
```

### scheduler

- **Type:** `any`

The Bukkit scheduler. Rarely needed — use `server.after()` and `@task` instead.

### scoreboard_manager

- **Type:** `any`

The server's scoreboard manager.

### structures

- **Type:** `list[str]`

All saved structure names.

---

## Methods

### broadcast

```python
server.broadcast(message: str)
```

Broadcast a message to all online players and the server console. Fire-and-forget; returns immediately.

- **Parameters:**
  - `message` (`str`) — The message to broadcast. Supports Minecraft color codes with `§`.

```python
server.broadcast("§a[Server]§r Restarting in 10 seconds!")
```

### execute

```python
server.execute(command: str)
```

Execute a command as the server console. This runs with full server permissions. Fire-and-forget; returns immediately.

- **Parameters:**
  - `command` (`str`) — The command to execute, without the leading `/`.

```python
server.execute("weather clear")
server.execute("give Steve diamond 64")
```

### world

```python
w = await server.world(name: str)
```

Get a world by name.

- **Parameters:**
  - `name` (`str`) — The world name (e.g. `"world"`, `"world_nether"`).
- **Returns:** `Awaitable[World]`

```python
nether = await server.world("world_nether")
```

### create_boss_bar

```python
bar = await server.create_boss_bar(title: str, color: BarColor, style: BarStyle)
```

Create a new boss bar.

- **Parameters:**
  - `title` (`str`) — Display title.
  - `color` (`BarColor`) — Bar color.
  - `style` (`BarStyle`) — Bar style.
- **Returns:** `Awaitable[BossBar]`

```python
bar = await server.create_boss_bar("Event Timer", BarColor.RED, BarStyle.SEGMENTED_6)
```

### get_advancement

```python
adv = await server.get_advancement(key: str)
```

Get an advancement by its namespaced key.

- **Parameters:**
  - `key` (`str`) — The advancement key (e.g. `"minecraft:story/mine_diamond"`).
- **Returns:** `Awaitable[Advancement]`

### after

```python
await server.after(ticks: int = 1, after: callable | None = None)
```

Pause execution for a number of ticks. Optionally run a callback after the wait.

- **Parameters:**
  - `ticks` (`int`) — Number of ticks to wait. Default `1`. (20 ticks = 1 second)
  - `after` (`callable | None`) — Optional callback to run after the wait completes.
- **Returns:** `Awaitable[None]`

```python
await server.after(20)  # Wait 1 second
await server.after(60)  # Wait 3 seconds

# With callback
await server.after(20, after=lambda: print("Done waiting!"))
```

### frame

```python
async with server.frame():
    player.send_message("Line 1")
    player.send_message("Line 2")
```

Async context manager that batches multiple bridge calls into a single network send. Useful for reducing round-trips when making many calls at once.

### atomic

```python
async with server.atomic() as num_failed:
    player.health = 20
    player.food_level = 20

print(int(num_failed))  # 0 when all calls succeeded
```

Context manager that batches calls as an atomic group. All calls succeed or fail together.
The `as` value is an int-like counter of calls aborted due to an atomic failure.

```python
with server.atomic() as num_failed:
  player.health = 20
  player.food_level = 20

print(int(num_failed))
```

### flush

```python
await server.flush()
```

Send all pending batched requests immediately. Use this inside a `frame()` or `atomic()` block if you need partial results before the block ends.

- **Returns:** `Awaitable[int]` — number of calls aborted in the flushed batch (usually `0`, non-zero on atomic abort).

---

## Structure Management

### save_structure

```python
await server.save_structure(name, world, x1, y1, z1, x2, y2, z2)
```

Save a region as a named structure.

- **Parameters:**
  - `name` (`str`) — Structure name.
  - `world` (`str`) — World name.
  - `x1, y1, z1` (`int`) — First corner.
  - `x2, y2, z2` (`int`) — Opposite corner.
- **Returns:** `Awaitable[None]`

### load_structure

```python
await server.load_structure(name, world, x, y, z, include_entities=False)
```

Load a saved structure at a location.

- **Parameters:**
  - `name` (`str`) — Structure name.
  - `world` (`str`) — World name.
  - `x, y, z` (`int`) — Placement origin.
  - `include_entities` (`bool`) — Whether to include saved entities. Default `False`.
- **Returns:** `Awaitable[None]`

### delete_structure

```python
await server.delete_structure(name)
```

Delete a saved structure.

- **Parameters:**
  - `name` (`str`) — Structure name to delete.
- **Returns:** `Awaitable[None]`

---

## World Management

### create_profile

```python
profile = await server.create_profile(uuid=None, name=None)
```

Create a `PlayerProfile` using a UUID, a name, or both. The result is a profile value; it does not change the account or player.

### create_world

```python
world = await server.create_world(name, *, environment="NORMAL", world_type="NORMAL", seed=None, generate_structures=True)
```

Create a new world.

- **Parameters:**
  - `name` (`str`) — World name.
  - `environment` (`str`) — `"NORMAL"`, `"NETHER"`, or `"THE_END"`. Default `"NORMAL"`.
  - `world_type` (`str`) — World type. Default `"NORMAL"`.
  - `seed` (`int | None`) — World seed. Default `None` (random).
  - `generate_structures` (`bool`) — Whether to generate structures. Default `True`.
- **Returns:** `Awaitable[World]`

### unload_world

```python
await server.unload_world(name)
```

Unload a world from the server.

- **Parameters:**
  - `name` (`str`) — World name to unload.
- **Returns:** `Awaitable[None]`
