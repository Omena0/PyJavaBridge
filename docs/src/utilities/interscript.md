---
title: Inter-Script Communication
subtitle: Send messages between scripts
---

# Inter-Script Communication

Scripts can exchange data and trigger actions in other scripts using the built-in messaging API. This is useful for coordinating multiple scripts that share state or respond to each other's events.

---

## script_send

```python
script_send(target: str, data: dict | None = None) -> None
```

Send a message to another script (or all scripts).

### Parameters

#### target

- **Type:** `str`

The target script name, or `"*"` to broadcast to all running scripts.

#### data

- **Type:** `dict | None`
- **Default:** `None`

Optional payload passed to the receiving script's handler.

### Usage

```python
# Send to a specific script by name
script_send("economy", {"action": "deposit", "player": "Steve", "amount": 100})

# Broadcast to all scripts
script_send("*", {"event": "server_restart", "seconds": 30})
```

### Notes

- Fire-and-forget: the call returns immediately and does not wait for a response.
- If the target script is not running, the message is silently dropped.
- The message is delivered asynchronously on the next tick.

---

## on_script_message

```python
on_script_message(handler: Callable[[ScriptMessage], Awaitable[None] | None]) -> None
```

Register a handler for incoming inter-script messages.

### Handler signature

```python
async def handler(message: ScriptMessage) -> None:
    ...
```

### ScriptMessage attributes

| Attribute | Type | Description |
|-----------|------|-------------|
| `source` | `str` | Name of the script that sent the message |
| `data` | `dict | None` | The payload, or `None` if no data was sent |

### Usage

```python
from bridge import on_script_message

@on_script_message
async def handle_msg(msg):
    if msg.data and msg.data.get("action") == "deposit":
        economy[msg.data["player"]] += msg.data["amount"]
        msg.sender.send_message(f"Deposited {msg.data['amount']} to {msg.data['player']}")
```

---

## get_scripts

```python
async def get_scripts() -> list[str]
```

Return the names of all currently running scripts.

### Usage

```python
@command("List running scripts")
async def scripts(e):
    names = await get_scripts()
    e.player.send_message(f"Running scripts: {', '.join(names) if names else '(none)'}")
```

---

## Example: Request/Response pattern

Although `script_send` is fire-and-forget, you can build request/response by including a correlation ID and having the receiver send a reply back:

```python
# Script A (client)
import uuid
from bridge import on_script_message, script_send

pending = {}

@on_script_message
async def handle_reply(msg):
    if msg.data and msg.data.get("correlation_id") in pending:
        fut = pending.pop(msg.data["correlation_id"])
        fut.set_result(msg.data)

@command("Ask economy for balance")
async def balance(e, target: str):
    corr_id = str(uuid.uuid4())
    fut = asyncio.get_event_loop().create_future()
    pending[corr_id] = fut
    script_send("economy", {"action": "get_balance", "player": target, "correlation_id": corr_id})
    try:
        reply = await asyncio.wait_for(fut, timeout=5.0)
        e.player.send_message(f"{target} has ${reply['balance']}")
    except asyncio.TimeoutError:
        e.player.send_message("§cEconomy script did not respond")

# Script B (economy)
economy = {"Steve": 100, "Alex": 50}

@on_script_message
async def handle_request(msg):
    action = msg.data.get("action")
    if action == "get_balance":
        player = msg.data["player"]
        balance = economy.get(player, 0)
        script_send(msg.source, {"correlation_id": msg.data["correlation_id"], "balance": balance})
```