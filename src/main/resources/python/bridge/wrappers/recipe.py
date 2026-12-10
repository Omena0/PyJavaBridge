from __future__ import annotations

from typing import Any, Dict, List, Optional

from bridge.wrappers._core import _connection
from bridge.types import Material
class Recipe:
    """Register custom crafting and smelting recipes."""

    @staticmethod
    def shaped(key: str, result: Material | str, shape: list, ingredients: dict, amount: int = 1) -> Any:
        """Create a shaped crafting recipe."""
        result_str = result if isinstance(result, str) else result.name
        ing = {k: (v if isinstance(v, str) else v.name) for k, v in ingredients.items()}
        return _connection.call(method="addShapedRecipe", target="server", args=[key, result_str, shape, ing, amount])

    @staticmethod
    def shapeless(key: str, result: Material | str, ingredients: list, amount: int = 1) -> Any:
        """Create a shapeless crafting recipe."""
        result_str = result if isinstance(result, str) else result.name
        ing = [(i if isinstance(i, str) else i.name) for i in ingredients]
        return _connection.call(method="addShapelessRecipe", target="server", args=[key, result_str, ing, amount])

    @staticmethod
    def furnace(key: str, input: Material | str, result: Material | str, experience: float = 0, cook_time: int = 200, amount: int = 1) -> Any:
        """Create a furnace smelting recipe."""
        input_str = input if isinstance(input, str) else input.name
        result_str = result if isinstance(result, str) else result.name
        return _connection.call(method="addFurnaceRecipe", target="server", args=[key, input_str, result_str, experience, cook_time, amount])

    @staticmethod
    def remove(key: str) -> Any:
        """Remove this object."""
        return _connection.call(method="removeRecipe", target="server", args=[key])


class LootTable:
    """Loot table wrapper for configuring loot drops."""

    __slots__ = ("_key", "_data")

    def __init__(self, key: str) -> None:
        """Initialise a new loot table wrapper."""
        self._key = str(key)
        self._data: dict[str, Any] = {}

    @property
    def key(self) -> str:
        """Loot table key."""
        return self._key

    def add_pool(self, name: str, rolls: int = 1, bonus_rolls: float = 0.0) -> None:
        """Add a loot pool."""
        self._data.setdefault("pools", []).append({
            "name": str(name),
            "rolls": int(rolls),
            "bonusRolls": float(bonus_rolls),
            "entries": [],
        })

    def add_item_entry(self, pool_name: str, item: str | Material, weight: int = 1, quality: float = 0.0, count: int = 1) -> None:
        """Add an item entry to a pool."""
        pools = self._data.setdefault("pools", [])
        for pool in pools:
            if pool.get("name") == pool_name:
                pool.setdefault("entries", []).append({
                    "type": "minecraft:item",
                    "name": item if isinstance(item, str) else item.name,
                    "weight": int(weight),
                    "quality": float(quality),
                    "count": int(count),
                })
                return
        raise KeyError(f"Pool '{pool_name}' not found")

    def set_function(self, pool_name: str, entry_index: int, function: str, params: dict) -> None:
        """Set an item entry function."""
        pools = self._data.get("pools", [])
        for pool in pools:
            if pool.get("name") == pool_name:
                entries = pool.get("entries", [])
                if 0 <= entry_index < len(entries):
                    entries[entry_index].setdefault("functions", []).append({
                        "function": str(function),
                        "params": dict(params),
                    })
                    return
                raise IndexError(f"Entry index {entry_index} out of range")
        raise KeyError(f"Pool '{pool_name}' not found")

    def apply(self) -> None:
        """Apply the loot table to the server."""
        _connection.call(method="setLootTable", target="server", args=[self._key, self._data])

