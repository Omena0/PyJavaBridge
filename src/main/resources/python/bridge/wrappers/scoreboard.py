from typing import Any, Dict, List, Optional

from bridge.wrappers._core import *
from bridge.wrappers.player import Player
from bridge.wrappers.server import Server
from bridge.wrappers import server as server
from bridge.wrappers.server import Server
class Scoreboard(ProxyBase):
    """Scoreboard API."""
    @classmethod
    def create(cls) -> Any:
        """Create a new empty scoreboard."""
        manager = server._call_sync("getScoreboardManager")
        return manager._call_sync("getNewScoreboard")

    def register_objective(self, name: str, criteria: str, display_name: str = "") -> Any:
        """Register a new scoreboard objective."""
        if display_name:
            return self._call("registerNewObjective", name, criteria, display_name)

        return self._call("registerNewObjective", name, criteria)

    def get_team(self, name: str) -> Any:
        """Look up a team by name."""
        return self._call_sync("getTeam", name)

    def register_team(self, name: str) -> Any:
        """Register a new scoreboard team."""
        return self._call("registerNewTeam", name)

    def get_objective(self, name: str) -> Any:
        """Look up an objective by name."""
        return self._call_sync("getObjective", name)

    @property
    def objectives(self) -> Any:
        """The objectives value."""
        return self._call_sync("getObjectives")

    @property
    def teams(self) -> Any:
        """The teams value."""
        return self._call_sync("getTeams")

    def clear_slot(self, slot: Any) -> None:
        """Clear the slot."""
        self._call_sync("clearSlot", slot)

class Team(ProxyBase):
    """Team API."""
    @classmethod
    def create(cls, name: str, scoreboard: Optional[Scoreboard] = None) -> Any:
        """Create a new team on the given scoreboard."""
        if scoreboard is None:
            scoreboard = Scoreboard.create()  # type: ignore[assignment]

        return scoreboard.register_team(name)  # type: ignore[union-attr]

    def add_entry(self, entry: str) -> Any:
        """Add a entry."""
        return self._call("addEntry", entry)

    def remove_entry(self, entry: str) -> Any:
        """Remove a entry."""
        return self._call("removeEntry", entry)

    @property
    def prefix(self) -> Any:
        """The team prefix."""
        return self._call_sync("getPrefix")

    @prefix.setter
    def prefix(self, value: str) -> None:
        """Set the the team prefix. Acknowledged: applied when the assignment returns."""
        self._call_sync("setPrefix", value)

    @property
    def suffix(self) -> Any:
        """The team suffix."""
        return self._call_sync("getSuffix")

    @suffix.setter
    def suffix(self, value: str) -> None:
        """Set the the team suffix. Acknowledged: applied when the assignment returns."""
        self._call_sync("setSuffix", value)

    @property
    def color(self) -> Any:
        """The color value."""
        return self._call_sync("getColor")

    @color.setter
    def color(self, color: Any) -> None:
        """Set the color value."""
        self._call_sync("setColor", color)

    @property
    def entries(self) -> Any:
        """The entries value."""
        return self._call_sync("getEntries")

class Objective(ProxyBase):
    """Objective API."""
    @classmethod
    def create(cls, name: str, criteria: str, display_name: str = "", scoreboard: Optional[Scoreboard] = None) -> Any:
        """Create a new scoreboard objective."""
        if scoreboard is None:
            scoreboard = Scoreboard.create()  # type: ignore[assignment]

        return scoreboard.register_objective(name, criteria, display_name)  # type: ignore[union-attr]

    @property
    def display_name(self) -> Any:
        """The objective display name."""
        return self._call_sync("getDisplayName")

    @display_name.setter
    def display_name(self, value: str) -> None:
        """Set the the objective display name. Acknowledged: applied when the assignment returns."""
        self._call_sync("setDisplayName", value)

    def get_score(self, entry: str) -> Any:
        """Return the score."""
        return self._call("getScore", entry)

    @property
    def name(self) -> Any:
        """The name value."""
        if self._handle is None:
            return self.fields.get("name")
        return self._call_sync("getName")

    @property
    def criteria(self) -> Any:
        """The criteria value."""
        return self._call_sync("getCriteria")

    @property
    def display_slot(self) -> Any:
        """The display slot value."""
        return self._call_sync("getDisplaySlot")

    @display_slot.setter
    def display_slot(self, slot: Any) -> None:
        """Set the display slot value."""
        self._call_sync("setDisplaySlot", slot)

class Advancement(ProxyBase):
    """Advancement API."""
    @classmethod
    def grant(cls, player: "Player", key: str) -> Any:
        """Grant this advancement to a player."""
        return player._call("grantAdvancement", key)

    @classmethod
    def revoke(cls, player: "Player", key: str) -> Any:
        """Revoke this advancement from a player."""
        return player._call("revokeAdvancement", key)

    @property
    def key(self) -> Any:
        """The key value."""
        return self._call_sync("getKey")

class AdvancementProgress(ProxyBase):
    """Advancement progress API."""
    @property
    def is_done(self) -> Any:
        """The is done value."""
        return self._call_sync("isDone")

    def award_criteria(self, name: str) -> Any:
        """Award a specific criterion to a player."""
        return self._call("awardCriteria", name)

    def revoke_criteria(self, name: str) -> Any:
        """Revoke a specific criterion from a player."""
        return self._call("revokeCriteria", name)

    @property
    def remaining_criteria(self) -> Any:
        """The remaining criteria value."""
        return self._call_sync("getRemainingCriteria")

    @property
    def awarded_criteria(self) -> Any:
        """The awarded criteria value."""
        return self._call_sync("getAwardedCriteria")

