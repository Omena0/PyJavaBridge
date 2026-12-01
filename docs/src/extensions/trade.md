---
title: TradeWindow [ext]
subtitle: Two-player trade GUI
---

# TradeWindow [ext]

`TradeWindow` opens a synchronized trade interface between two players.

```python
from bridge.extensions import TradeWindow
```

---

## Constructor

```python
TradeWindow(bank=None, delay=3)
```

- **Parameters:**
  - `bank` (`Bank | None`) — Optional bank for balance adjustments.
  - `delay` (`int`) — Countdown seconds after both confirm (anti-dupe).

---

## Methods

### open(p1, p2)

Open the trade GUI for both players.

### close(player)

Close the trade for both participants.

---

## Decorators

### @trade.on_trade

```python
@trade.on_trade
def traded(p1, p2, items1, items2, balance1, balance2):
    print(f"Trade between {p1.name} and {p2.name} completed")
```

The callback receives both players, the item lists offered by each side, and the accepted bank balance offers. It runs after both players confirm and the anti-dupe delay elapses.

---

## Features

- Both players see each other's offers in real time.
- Balance adjustment buttons (+1, +10, -1) when a bank is set.
- Both must confirm before the trade executes.
- Bank transfers are validated and refunded if either side cannot pay.
- Anti-dupe countdown delay.
- Cancelling closes both windows, resets confirmation, and does not move items or balances.
