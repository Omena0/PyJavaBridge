from __future__ import annotations

from typing import Any, Dict, List, Optional

from bridge.wrappers._core import *
from bridge.wrappers.item import Item
def _get_Item():
    from bridge.wrappers.item import Item
    return Item

class ItemBuilder:
    """Fluent builder for Item objects."""

    def __init__(self, material: Any) -> None:
        """Initialise a new ItemBuilder."""
        if isinstance(material, str):
            material = Material.from_name(material.upper())

        self._material = material
        self._amount: int = 1
        self._name: Optional[str] = None
        self._lore: List[str] = []
        self._custom_model_data: Optional[int] = None
        self._attributes: List[Dict[str, Any]] = []
        self._nbt: Optional[Dict[str, Any]] = None
        self._enchantments: Dict[str, int] = {}
        self._unbreakable_flag: bool = False
        self._glow_flag: bool = False
        self._item_flags: List[str] = []

    def amount(self, n: int) -> ItemBuilder:
        """Set the item stack amount."""
        self._amount = int(n)
        return self

    def name(self, n: str) -> ItemBuilder:
        """Set the item display name."""
        self._name = str(n)
        return self

    def lore(self, *lines: str) -> ItemBuilder:
        """Set the item lore lines."""
        self._lore = list(lines)
        return self

    def add_lore(self, line: str) -> ItemBuilder:
        """Add a lore."""
        self._lore.append(str(line))
        return self

    def enchant(self, enchantment: str, level: int = 1) -> ItemBuilder:
        """Enchant the item."""
        self._enchantments[enchantment.lower()] = int(level)
        return self

    def unbreakable(self, value: bool = True) -> ItemBuilder:
        """Set whether the item is unbreakable."""
        self._unbreakable_flag = bool(value)
        return self

    def glow(self, value: bool = True) -> ItemBuilder:
        """Set whether the item should glow."""
        self._glow_flag = bool(value)
        return self

    def custom_model_data(self, value: int) -> ItemBuilder:
        """Set the custom model data value."""
        self._custom_model_data = int(value)
        return self

    def model(self, model: str) -> ItemBuilder:
        """Set the new 1.21.11 `item_model` property.

        `model` should be a resource location string (e.g. "myns:models/item/custom_sword").
        This writes the value into the built item's `item_model` field.
        """
        self._item_model = str(model)
        return self

    def attributes(self, attrs: List[Dict[str, Any]]) -> ItemBuilder:
        """Set item attributes."""
        self._attributes = list(attrs)
        return self

    def add_attribute(self, attribute: str, amount: float, operation: str = "ADD_NUMBER") -> ItemBuilder:
        """Add a attribute."""
        self._attributes.append({"attribute": attribute, "amount": float(amount), "operation": operation})
        return self

    def nbt(self, data: Dict[str, Any]) -> ItemBuilder:
        """Set NBT data on the item."""
        self._nbt = dict(data)
        return self

    def flag(self, *flags: str) -> ItemBuilder:
        """Add an item flag."""
        self._item_flags.extend(str(f).upper() for f in flags)
        return self

    def build(self) -> Item:
        """Build the object."""
        fields: Dict[str, Any] = {"type": self._material, "amount": self._amount}
        if self._name is not None:
            fields["name"] = self._name

        if self._lore:
            fields["lore"] = list(self._lore)

        if self._custom_model_data is not None:
            fields["customModelData"] = self._custom_model_data

        if self._attributes:
            fields["attributes"] = list(self._attributes)

        if self._nbt:
            fields["nbt"] = dict(self._nbt)

        if self._enchantments:
            fields["enchantments"] = dict(self._enchantments)

        if self._unbreakable_flag:
            fields["unbreakable"] = True

        if self._glow_flag:
            fields["glow"] = True

        if self._item_flags:
            fields["item_flags"] = list(self._item_flags)

        if getattr(self, "_item_model", None) is not None:
            fields["item_model"] = self._item_model

        return _get_Item()(handle=None, fields=fields)

    @classmethod
    def from_item(cls, item: Item) -> ItemBuilder:
        """Create a builder from an existing item."""
        builder = cls(item.type)
        builder._amount = item.fields.get("amount", 1) if hasattr(item, "fields") else 1
        builder._name = item.fields.get("name") if hasattr(item, "fields") else None
        builder._lore = list(item.fields.get("lore") or []) if hasattr(item, "fields") else []
        if hasattr(item, "fields"):
            builder._custom_model_data = item.fields.get("customModelData")
            builder._attributes = list(item.fields.get("attributes") or [])
            builder._nbt = dict(item.fields["nbt"]) if "nbt" in item.fields else None
            builder._enchantments = dict(item.fields.get("enchantments") or {})
            builder._unbreakable_flag = bool(item.fields.get("unbreakable"))
            builder._glow_flag = bool(item.fields.get("glow"))
            builder._item_flags = list(item.fields.get("item_flags") or [])

        return builder

