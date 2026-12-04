from __future__ import annotations

from __future__ import annotations

from typing import Any, Dict, List, Optional
import asyncio
import time
import threading
from bridge.wrappers._core import *
class WorldTime:
    """Represents a Minecraft world time of day (0-24000 ticks).

    Well-known times:
        WorldTime.DAWN      = 0
        WorldTime.NOON      = 6000
        WorldTime.DUSK      = 12000
        WorldTime.MIDNIGHT  = 18000
    """
    DAWN: WorldTime | None = None
    NOON: WorldTime | None = None
    DUSK: WorldTime | None = None
    MIDNIGHT: WorldTime | None = None

    def __init__(self, ticks: int) -> None:
        """Initialise a new WorldTime."""
        self.ticks = ticks % 24000

    @classmethod
    def from_hours(cls, hours: float) -> WorldTime:
        """Create a WorldTime from fractional hours (0.0–24.0)."""
        mc_hours = (hours - 6.0) % 24.0
        return cls(int(mc_hours * 1000))

    @property
    def hours(self) -> float:
        """The hours value."""
        return ((self.ticks / 1000.0) + 6.0) % 24.0

    @property
    def is_day(self) -> bool:
        """The is day value."""
        return 0 <= self.ticks < 12000

    @property
    def is_night(self) -> bool:
        """The is night value."""
        return self.ticks >= 12000

    def __eq__(self, other: object) -> bool:
        """Check equality."""
        if isinstance(other, WorldTime):
            return self.ticks == other.ticks

        if isinstance(other, int):
            return self.ticks == other % 24000

        return NotImplemented

    def __hash__(self) -> int:
        """Return the hash."""
        return hash(self.ticks)

    def __int__(self) -> int:
        """Return the integer value."""
        return self.ticks

    def __repr__(self) -> str:
        """Return a string representation."""
        h = self.hours
        hh = int(h)
        mm = int((h - hh) * 60)
        return f"WorldTime(ticks={self.ticks}, {hh:02d}:{mm:02d})"

WorldTime.DAWN     = WorldTime(0)
WorldTime.NOON     = WorldTime(6000)
WorldTime.DUSK     = WorldTime(12000)
WorldTime.MIDNIGHT = WorldTime(18000)

_at_time_handlers: Dict[str, List[tuple]] = {}
_start_at_time_loop_done = False
_at_time_loop_lock = threading.Lock()



def _start_at_time_loop() -> None:
    """Start the event dispatch loop for time-based events."""
    global _start_at_time_loop_done
    if not _start_at_time_loop_done:
        _start_at_time_loop_done = True
        import asyncio
        asyncio.get_event_loop().call_soon(_check_at_time_handlers)


def _check_at_time_handlers() -> None:
    """Check and dispatch any time-based events that are due."""
    now = int(time.time() * 20)  # Current Minecraft tick
    for world_name, handlers in list(_at_time_handlers.items()):
        remaining = []
        for target_ticks, handler in handlers:
            if target_ticks <= now:
                handler()
            else:
                remaining.append((target_ticks, handler))
        _at_time_handlers[world_name] = remaining
    # Schedule next check
    import asyncio
    asyncio.get_event_loop().call_later(0.1, _check_at_time_handlers)
