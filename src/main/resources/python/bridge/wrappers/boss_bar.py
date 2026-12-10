from __future__ import annotations

from typing import TYPE_CHECKING, Any, List, Optional

from bridge.wrappers._core import ProxyBase
from bridge.types import BarColor, BarStyle

if TYPE_CHECKING:
    from bridge import *

class BossBar(ProxyBase):
    """Boss bar API."""
    @classmethod
    def create(cls, title: str, color: Optional[BarColor] = None, style: Optional[BarStyle] = None, players: Optional[List[Player]] = None) -> Any:
        """Create a new boss bar with the given title, colour, and style."""
        if color is None:
            color = BarColor.from_name("PINK")

        if style is None:
            style = BarStyle.from_name("SOLID")

        from bridge import server
        bar = server._call_sync("createBossBar", title, color, style)
        if players:
            for player in players:
                bar.add_player(player)

        return bar

    def add_player(self, player: Player) -> Any:
        """Add a player."""
        return self._call("addPlayer", player)

    def remove_player(self, player: Player) -> Any:
        """Remove a player."""
        return self._call("removePlayer", player)

    @property
    def title(self) -> Any:
        """The title value."""
        return self._call_sync("getTitle")

    @title.setter
    def title(self, title: str) -> None:
        """Set the title value."""
        self._call_sync("setTitle", title)

    @property
    def progress(self) -> Any:
        """The progress value."""
        return self._call_sync("getProgress")

    @progress.setter
    def progress(self, value: float) -> None:
        """Set the progress value."""
        self._call_sync("setProgress", value)

    @property
    def color(self) -> Any:
        """The color value."""
        return self._call_sync("getColor")

    @color.setter
    def color(self, color: BarColor) -> None:
        """Set the color value."""
        self._call_sync("setColor", color)

    @property
    def style(self) -> Any:
        """The style value."""
        return self._call_sync("getStyle")

    @style.setter
    def style(self, style: BarStyle) -> None:
        """Set the style value."""
        self._call_sync("setStyle", style)

    @property
    def visible(self) -> Any:
        """The visible value."""
        return self._call_sync("isVisible")

    @visible.setter
    def visible(self, value: bool) -> None:
        """Set the visible value."""
        self._call_sync("setVisible", value)

