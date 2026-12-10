from __future__ import annotations

from typing import TYPE_CHECKING, Any, Dict, List, Optional

from bridge.wrappers._core import ProxyBase
from bridge.types import EffectType

if TYPE_CHECKING:
    from bridge import *

class Potion(ProxyBase):
    """Potion API (legacy)."""
    @classmethod
    def apply(cls, player: Player, effect_type: Optional[EffectType | str] = None, duration: int = 0, amplifier: int = 0, ambient: bool = False, particles: bool = True, icon: bool = True) -> Any:
        """Apply the effect."""
        from bridge.wrappers.world import Effect
        return Effect.apply(player, effect_type, duration, amplifier, ambient, particles, icon)

    @property
    def type(self) -> Any:
        """The type value."""
        return self._call_sync("getType")

    @property
    def level(self) -> Any:
        """The level value."""
        return self._call_sync("getLevel")

