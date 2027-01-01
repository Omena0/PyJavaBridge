---
title: Decorators
subtitle: Register event handlers, commands, and repeating tasks
---

# Decorators

PyJavaBridge uses Python decorators to register event handlers, commands, and repeating tasks. Your decorated functions are discovered automatically when the script loads.

---

## @event

```python
@event
async def player_join(e):
    e.player.send_message("Welcome!")
```

Register a function as an event handler. The function name determines the event type — it is converted from `snake_case` to `PascalCase` and `Event` is appended. For example, `player_join` becomes `PlayerJoinEvent`.

### Signature

```py
@event(*, once_per_tick=False, priority="NORMAL", throttle_ms=0)
```

### Parameters

#### once_per_tick

- **Type:** `bool`
- **Default:** `False`

When `True`, the handler is called at most once per server tick, even if the event fires multiple times. Useful for high-frequency events like `player_move`.

```python
@event(once_per_tick=True)
async def player_move(e):
    # Called at most once per tick per event, not every micro-movement
    pass
```

#### non_blocking

- **Type:** `bool`
- **Default:** `False`

When `True`, the server does not wait for the handler to complete before continuing. Use for fire-and-forget handlers that perform slow I/O (database, HTTP, etc.) and should not block the main thread. The handler's return value is ignored.

```python
@event(non_blocking=True)
async def player_chat(e):
    # This runs asynchronously; chat is not delayed
    await http_post("https://discord.example.com/log", {"msg": e.message})
```

#### event_type

- **Type:** `str | None`
- **Default:** `None`

Override name-based event discovery with a fully qualified Java event class name. This also allows subscriptions to event classes supplied by other plugins. The selected class must extend Bukkit's `Event` and expose the standard static `getHandlerList()` method.

```python
@event(event_type="com.example.plugin.CustomEvent")
async def custom_event(e):
    pass
```

#### ignore_cancelled

- **Type:** `bool`
- **Default:** `False`

When `True`, this subscription skips events that are already cancelled when Bukkit dispatches them to the listener. The default continues to receive cancelled events.

```python
@event(ignore_cancelled=True)
async def player_interact(e):
    # Only receives interactions that are not already cancelled.
    pass
```

#### priority

- **Type:** `str`
- **Default:** `"NORMAL"`

The Bukkit event priority. Determines the order in which handlers run. Options (lowest runs first):

| Priority | Description |
| -------- | ----------- |
| `LOWEST` | Runs first. Use for early cancellation. |
| `LOW` | Runs before normal handlers. |
| `NORMAL` | Default priority. |
| `HIGH` | Runs after normal handlers. |
| `HIGHEST` | Runs last before monitor. |
| `MONITOR` | Read-only observation. Do not modify the event. |

```python
@event(priority="HIGH")
async def block_break(e):
    # This runs after NORMAL-priority handlers
    pass
```

#### throttle_ms

- **Type:** `int`
- **Default:** `0`

Minimum milliseconds between handler invocations. If the event fires more frequently, extra invocations are silently dropped.

```python
@event(throttle_ms=500)
async def player_interact(e):
    # At most once every 500ms, prevents spam-clicking abuse
    pass
```

### Bare decorator

You can use `@event` without parentheses for the default settings:

```python
@event
async def player_quit(e):
    server.broadcast(f"{e.player.name} left!")
```

---

## @command

The `aliases` option registers additional labels for the same command. Invoking an alias dispatches to the original handler, and aliases are replaced along with the command during script reload.

If `description` is omitted, the handler's docstring supplies it. The `usage` option sets the usage text shown by the server's command help system.

```python
@command(aliases=["market", "bazaar"], usage="/shop [item]")
async def shop(e):
    pass
```


```python
@command("Greet a player", permission="myplugin.greet")
async def greet(e):
    e.player.send_message("Hello!")
```

Register a function as a script command. The command is automatically available as `/functionname` (or as specified via the `name` parameter). Command arguments are parsed from the function's additional parameters after `event`.

Parameter annotations convert arguments before the handler runs. The runtime
supports `str`, `int`, `float`, `bool`, PJB enum types such as `Material`, and
unions such as `int | None`. Optional parameters use their Python defaults when
omitted. Named arguments can be supplied as `name:value`; duplicate positional
and named values are reported to the sender instead of being silently ignored.

```python
@command()
async def give_item(event, material: Material, amount: int = 1):
    ...

@command()
async def set_limit(event, limit: int | None):
    # /set_limit none passes None; an integer token passes int.
    ...
```

### Signature

```py
@command(description=None, *, name=None, permission=None, tab_complete=None, aliases=None, usage=None)
```

### Parameters

#### description

- **Type:** `str | None`
- **Default:** `None`

A human-readable description of the command. This is the first positional argument.

```python
@command("Teleport to spawn")
async def spawn(e):
    ...
```

The description appears in `/help` and tab completion.

#### aliases

- **Type:** `list[str] | tuple[str, ...] | None`
- **Default:** `None`

Additional command labels that invoke the same handler. Aliases are normalized to lowercase and refreshed when the script reloads.

#### usage

- **Type:** `str | None`
- **Default:** `None`

Usage text shown by Bukkit's command help system. When omitted, the command uses its default `/<name>` usage.

#### name

- **Type:** `str | None`
- **Default:** `None` (uses function name)

Override the command name. By default the function name is used. If the function name starts with `cmd_`, the prefix is automatically stripped.

```python
@command("Teleport home", name="home")
async def teleport_home(e):
    # Registered as /home, not /teleport_home
    ...
```

```python
@command("Greet a player")
async def cmd_greet(e):
    # Registered as /greet, not /cmd_greet
    e.player.send_message("Hello!")
```

#### permission

- **Type:** `str | None`
- **Default:** `None`

Permission node required to use the command. Players without this permission cannot execute it.

```python
@command("Ban a player", permission="admin.ban")
async def ban(e, target: str):
    ...
```

#### tab_complete

- **Type:** `dict[int, list[str]] | None`
- **Default:** `None`

Static tab completion suggestions per argument position (0-indexed). Use `-1` as a wildcard for all positions without their own entry. For dynamic completions, see the `@my_command.tab_complete` decorator below.

```python
@command("Set game mode", tab_complete={
    0: ["survival", "creative", "adventure", "spectator"]
})
async def gamemode(e, mode: str):
    ...
```

```python
@command("Teleport to a place", tab_complete={
    0: ["spawn", "home", "shop", "arena"],
})
async def tp(e, place: str):
    ...
```

Wildcard example — suggest the same options for any argument position:

```python
@command("Tag players", tab_complete={
    -1: ["vip", "admin", "builder", "mod"]
})
async def tag(e, *tags):
    ...
```

### Dynamic tab completion

For dynamic completions that depend on server state (online players, entities, etc.), use the `@my_command.tab_complete` decorator:

```python
@command("Teleport to a player")
async def tp(e, target: str):
    ...

@tp.tab_complete
async def tp_complete(sender, args):
    # args is the list of current arguments being typed
    players = server.players
    names = [p.name for p in players]
    # Filter by what the user has typed so far
    partial = args[-1].lower() if args else ""
    return [n for n in names if n.lower().startswith(partial)]
```

The tab completion handler receives:

- **sender** — the player or command sender requesting completions
- **args** — list of current argument strings (the last one is being typed)

It should return a list of suggestion strings. The handler can be `async` or synchronous.

```python
@command("Give item to player")
async def give(e, player: str, item: str, amount: str = "1"):
    ...

@give.tab_complete
async def give_complete(sender, args):
    if len(args) <= 1:
        # First arg: player names
        players = server.players
        partial = args[0].lower() if args else ""
        return [p.name for p in players if p.name.lower().startswith(partial)]
    elif len(args) == 2:
        # Second arg: item types
        items = ["diamond", "iron_ingot", "gold_ingot", "emerald"]
        partial = args[1].lower()
        return [i for i in items if i.startswith(partial)]
    elif len(args) == 3:
        # Third arg: amounts
        return ["1", "16", "32", "64"]
    return []
```

### Command context typing

The first handler parameter is typed as `CommandContext`. It exposes the command sender, optional player/location/world information, the command label, command name, and parsed argument strings. Its `fields` mapping uses the optional `CommandFields` TypedDict.

The decorator preserves annotations on parameters after the context parameter, so IDEs and type checkers retain argument types such as `str`, `int`, `float`, and `bool`:

```python
@command("Give items")
async def give(context, material: str, amount: int = 1):
    ...
```
### Command arguments

Extra function parameters after the event become command arguments. They are parsed positionally from the player's input and converted according to the parameter annotations:

```python
@command("Give items")
async def give(e, material: str, amount: int = 1):
    # /give diamond 64
    # material = "diamond", amount = 64 (int)
    await Item.give(e.player, material, amount)
```

Supported annotations are `str`, `int`, `float`, and `bool`. Unannotated parameters and parameters annotated with `str` receive strings. Boolean tokens accept `1/0`, `true/false`, `yes/no`, and `on/off`. If a token cannot be converted, the command is not executed and the sender receives an `Invalid argument` message.

```python
@command("Set a player's health")
async def set_health(e, target: str, health: float):
    player = server.get_player(target)
    player.health = health
```

---

## Console command senders

When a command is run from the server console (not by a player), the `event.player` passed to the handler is a **ConsolePlayer** — a lightweight wrapper that mimics the Player API for common operations.

### ConsolePlayer properties and methods

| Member | Type | Notes |
|--------|------|-------|
| `name` | `str` | Always `"CONSOLE"` |
| `uuid` | `UUID` | All-zero UUID (`00000000-0000-0000-0000-000000000000`) |
| `is_op()` | `bool` | Always `True` |
| `has_permission(permission)` | `bool` | Always `True` |
| `send_message(message)` | `None` | Prints to server console (no player chat) |
| `play_sound(...)` | `None` | No-op (console has no audio) |
| `kick(reason)` | `None` | No-op (console cannot be kicked) |

### Checking for real players

If your command handler needs to distinguish between players and console:

```python
@command("Teleport to player")
async def tp(e, target: str):
    # Only works for real players; console has no location
    if e.player.name == "CONSOLE":
        e.player.send_message("§cOnly players can teleport.")
        return
    await e.player.teleport(server.get_player(target).location)
```

### Automatic wrapping

The `@command` decorator automatically wraps non-player command senders (console, command blocks, RCON) with ConsolePlayer. You don't need to handle them differently unless you access player-only properties like `location`, `inventory`, or `health`.

---

## @task

```python
@task(interval=20, delay=0)
async def tick_loop():
    ...
```

Register a repeating async task. The function is called repeatedly at the specified interval after an optional initial delay.

### Signature

```py
@task(*, interval=20, delay=0)
```

### Parameters

#### interval

- **Type:** `int`
- **Default:** `20`

Ticks between invocations. Minecraft runs at 20 ticks per second, so `interval=20` means once per second, `interval=1` means every tick.

#### delay

- **Type:** `int`
- **Default:** `0`

Initial delay in ticks before the first invocation. Use this to wait for the server to fully start.

```python
@task(interval=20*60, delay=20*5)
async def auto_save():
    # Runs every 60 seconds, starting 5 seconds after script load
    server.execute("save-all")
```

### Notes

- Task functions take **no arguments** (unlike event/command handlers).
- The task is cancelled automatically when the script is unloaded.
- The next interval starts after the function finishes, so runs never overlap.
- An error in one run is logged and does not stop later runs.

### Stopping and restarting

`@task` and `@on_tick` return a `ScheduledTask`:

- `.cancel()` stops future runs. A run already in progress finishes normally, so a task can cancel itself.
- `.start()` restarts a cancelled task, including its initial `delay`. It does nothing if the task is running.
- `.cancelled` is `True` while the task is stopped.

Calling the task, such as `countdown()`, runs the function once without affecting the schedule.

```python
remaining = 10

@task(interval=20)
async def countdown():
    global remaining
    server.broadcast(f"Starting in {remaining}")
    remaining -= 1
    if remaining == 0:
        countdown.cancel()
```

---

## @on_tick

```python
@on_tick
def tick(event: TickEvent):
    if event.tick % 20 == 0:
        server.broadcast(f"tick {event.tick}")
```

Run a function every server tick, or every `interval` ticks with `@on_tick(interval=5, delay=0)`. It works like
`@task`, including `.cancel()` and `.start()`, but passes a `TickEvent` whose `tick` counts the calls since the
handler started.

---

## @async_task

```python
from bridge import async_task

@async_task
async def do_work():
    await something()
```

Make an `async def` fire-and-forget safe. The decorated function returns a `BridgeCall` when called — the coroutine is immediately scheduled as a background task.

Callers can `await` the result to wait for completion, or ignore it to let it run in the background. This matches the behaviour of built-in bridge API calls.

### Signature

```py
@async_task
```

### Usage

```python
@async_task
async def build_arena():
    await world.fill(x1, y1, z1, x2, y2, z2, "stone")

# Fire-and-forget:
build_arena()

# Or await:
await build_arena()
```

### Notes

- Works on both module-level functions and methods.
- The return value is a `BridgeCall`, which is an `Awaitable`.
- Unawaited errors are silently logged (same as unawaited bridge API calls).

---

## @preserve

```python
@preserve
def player_scores():
    return {}
```

Persist a variable across hot reloads. Decorate a no-arg factory function. On first load, the factory runs and its return value is cached to disk as JSON. On subsequent reloads, the cached value is returned instead.

### Signature

```py
@preserve
```

### Usage

```python
@preserve
def kill_counts():
    return {}

@event
async def entity_death(e):
    if e.entity.type.name == "ZOMBIE":
        killer = e.entity.source
        if killer:
            kill_counts[killer.name] = kill_counts.get(killer.name, 0) + 1
```

### Notes

- Only works with JSON-serializable return values.
- Data is stored in `plugins/PyJavaBridge/preserve/<function_qualname>.json`.
- The value is loaded once at script start and saved on script unload, server shutdown, and normal process exit.

---

## fire_event

```python
fire_event(event_name, data=None)
```

Fire a custom event that all scripts (including the calling script) can listen to. This enables cross-script communication.

### Signature

```py
fire_event(event_name: str, data: dict | None = None) -> None
```

### Parameters

#### event_name

- **Type:** `str`

The custom event name. Listeners subscribe using the `@event` decorator with a matching function name (snake_case).

#### data

- **Type:** `dict | None`
- **Default:** `None`

Optional data payload passed to listeners via the event object.

### Usage

```python
# Script A: fire a custom event
fire_event("quest_complete", {"player": player.name, "quest": "dragon_slayer"})

# Script B: listen for it
@event
async def quest_complete(e):
    server.broadcast(f"{e.player} completed {e.quest}!")
```
