from __future__ import annotations

from bridge.wrappers._core import *
from bridge.wrappers.world import Firework
from bridge.wrappers.player import Player
from bridge.wrappers.potion import Potion
from bridge.wrappers.world import World
from bridge.wrappers.location import Location
from bridge.types import Material
from bridge.errors import BridgeError
from typing import Any, Dict, List, Optional

def _get_World():
    from bridge.wrappers.world import World
    return World

class Item(ProxyBase):
    """Item (ItemStack) API."""
    @classmethod
    def drop(cls, location: Location, amount: int = 1, material: Material | str | None = None, **kwargs: Any) -> Any:
        """Drop items at a location."""
        world = location.world
        if isinstance(world, str):
            world = _get_World()(name=world)

        if world is None:
            raise BridgeError("Location must have a world to drop an item")

        if isinstance(cls, type):
            if material is None:
                raise ValueError("Material must be set when calling as a classmethod.")

            item = Item(material=material, amount=amount, **kwargs)
        else:
            item = cls

        return world._call("dropItem", location, item)

    @classmethod
    def give(cls, player: "Player", material: Material | str | None = None, amount: int = 1, **kwargs: Any) -> Any:
        """Give items to a player."""
        if isinstance(cls, type):
            if material is None:
                raise ValueError("Material must be set when calling as a classmethod.")

            item = Item(material=material, amount=amount, **kwargs)
        else:
            item = cls

        return player.inventory.add_item(item)

    def __init__(self, material: Optional[Material | str] = None, amount: int = 1, name: Optional[str] = None, lore: Optional[List[str]] = None, custom_model_data: Optional[int] = None, attributes: Optional[List[Dict[str, Any]]] = None, nbt: Optional[Dict[str, Any]] = None, handle: Optional[int] = None, type_name: Optional[str] = None, fields: Optional[Dict[str, Any]] = None, target: Optional[str] = None) -> None:
        """Initialise a new Item."""
        if handle is None and fields is None and material is not None:
            if isinstance(material, str):
                material = Material.from_name(material.upper())

            fields = {"type": material, "amount": int(amount)}
            if name is not None:
                fields["name"] = str(name)

            if lore is not None:
                fields["lore"] = list(lore)

            if custom_model_data is not None:
                fields["customModelData"] = int(custom_model_data)

            if attributes is not None:
                fields["attributes"] = list(attributes)

            if nbt is not None:
                fields["nbt"] = nbt

            super().__init__(handle=None, type_name=type_name, fields=fields, target=target)
        else:
            super().__init__(handle=handle, type_name=type_name, fields=fields, target=target)

    @property
    def type(self) -> Any:
        """The type value."""
        return self.fields.get("type")

    @property
    def amount(self) -> Any:
        """The amount value."""
        if self._handle is None:
            return int(self.fields.get("amount", 1) or 1)
        return self._call_sync("getAmount")

    @amount.setter
    def amount(self, value: int) -> None:
        """Set the amount value."""
        self._call_sync("setAmount", value)

    @property
    def name(self) -> Any:
        """The name value."""
        if self._handle is None:
            return self.fields.get("name")
        return self._call_sync("getName")

    @name.setter
    def name(self, name: str) -> None:
        """Set the name value."""
        if self._handle is None:
            self.fields["name"] = str(name)
            return

        self._call_sync("setName", name)


    @property
    def lore(self) -> Any:
        """The lore value."""
        if self._handle is None:
            return list(self.fields.get("lore") or [])
        return self._call_sync("getLore")

    @lore.setter
    def lore(self, lore: List[str]) -> None:
        """Set the lore value."""
        if self._handle is None:
            self.fields["lore"] = list(lore)
            return

        self._call_sync("setLore", lore)


    @property
    def custom_model_data(self) -> Any:
        """The custom model data value."""
        return self._call_sync("getCustomModelData")

    @custom_model_data.setter
    def custom_model_data(self, value: int) -> None:
        """Set the custom model data value."""
        if self._handle is None:
            self.fields["customModelData"] = int(value)
            return

        self._call_sync("setCustomModelData", value)

    @property
    def attributes(self) -> Any:
        """The attributes value."""
        return self._call_sync("getAttributes")

    @attributes.setter
    def attributes(self, attributes: List[Dict[str, Any]]) -> None:
        """Set the attributes value."""
        if self._handle is None:
            self.fields["attributes"] = list(attributes)
            return

        self._call_sync("setAttributes", attributes)

    @property
    def nbt(self) -> Any:
        """The nbt value."""
        return self._call_sync("getNbt")

    @nbt.setter
    def nbt(self, nbt: Dict[str, Any]) -> None:
        """Set the nbt value."""
        if self._handle is None:
            self.fields["nbt"] = nbt
            return

        self._call_sync("setNbt", nbt)

    def clone(self) -> Any:
        """Create a copy."""
        return self._call("clone")

    def is_similar(self, other: Item) -> Any:
        """Check if similar."""
        return self._call("isSimilar", other)

    @property
    def max_stack_size(self) -> Any:
        """The max stack size value."""
        return self._call_sync("getMaxStackSize")

    @property
    def durability(self) -> int:
        """The durability value."""
        return self._call_sync("getDurability")

    @durability.setter
    def durability(self, value: int) -> None:
        """Set the durability value."""
        self._call_sync("setDurability", int(value))

    @property
    def max_durability(self) -> int:
        """The max durability value."""
        return self._call_sync("getMaxDurability")

    @property
    def enchantments(self) -> dict:
        """The enchantments value."""
        return self._call_sync("getEnchantments")

    def add_enchantment(self, enchantment: str, level: int = 1) -> Any:
        """Add a enchantment."""
        return self._call("addEnchantment", enchantment, level)

    def remove_enchantment(self, enchantment: str) -> Any:
        """Remove a enchantment."""
        return self._call("removeEnchantment", enchantment)

    @property
    def item_flags(self) -> list:
        """The item flags value."""
        return self._call_sync("getItemFlags")

    @item_flags.setter
    def item_flags(self, flags: list) -> None:
        """Set the item flags value."""
        self._call_sync("addItemFlags", *flags)

    def add_item_flags(self, *flags: str) -> Any:
        """Add a item flags."""
        return self._call("addItemFlags", *flags)

    def remove_item_flags(self, *flags: str) -> Any:
        """Remove a item flags."""
        return self._call("removeItemFlags", *flags)

    @property
    def is_unbreakable(self) -> bool:
        """The is unbreakable value."""
        return self._call_sync("isUnbreakable")

    @is_unbreakable.setter
    def is_unbreakable(self, value: bool) -> None:
        """Set the is unbreakable value."""
        self._call_sync("setUnbreakable", value)


# ── ItemMeta Hierarchy ─────────────────────────────────────────────────


class ItemMeta:
    """Base class for item meta (ItemStack metadata like enchantments, display name, lore)."""

    __slots__ = ("_item", "_meta_data")

    def __init__(self, item: Item | None = None) -> None:
        """Create a new ItemMeta.

        Args:
            item: Optional Item to associate with this meta.
        """
        self._item = item
        self._meta_data: dict[str, Any] = {}

    @property
    def item(self) -> Item | None:
        """The owning item, if any."""
        return self._item

    def get(self, key: str) -> Any:
        """Get a meta value by key."""
        return self._meta_data.get(key)

    def set(self, key: str, value: Any) -> None:
        """Set a meta value by key."""
        self._meta_data[key] = value

    def remove(self, key: str) -> None:
        """Remove a meta value by key."""
        self._meta_data.pop(key, None)

    def keys(self) -> list[str]:
        """Return all meta keys."""
        return list(self._meta_data.keys())

    def apply_to(self, item: Item) -> None:
        """Apply this meta to an Item."""
        for key, value in self._meta_data.items():
            item._call_sync("setItemMeta", key, value)


class SkullMeta(ItemMeta):
    """Skull item meta - player skull texture and owner."""

    @property
    def owner(self) -> str | None:
        """Skull owner name."""
        return self._meta_data.get("owner")

    @owner.setter
    def owner(self, value: str | None) -> None:
        if value is None:
            self._meta_data.pop("owner", None)
        else:
            self._meta_data["owner"] = str(value)

    @property
    def owner_uuid(self) -> str | None:
        """Skull owner UUID."""
        return self._meta_data.get("ownerUuid")

    @owner_uuid.setter
    def owner_uuid(self, value: str | None) -> None:
        if value is None:
            self._meta_data.pop("ownerUuid", None)
        else:
            self._meta_data["ownerUuid"] = str(value)


class BookMeta(ItemMeta):
    """Book item meta - title, author, pages."""

    @property
    def title(self) -> str | None:
        """Book title."""
        return self._meta_data.get("title")

    @title.setter
    def title(self, value: str | None) -> None:
        if value is None:
            self._meta_data.pop("title", None)
        else:
            self._meta_data["title"] = str(value)

    @property
    def author(self) -> str | None:
        """Book author."""
        return self._meta_data.get("author")

    @author.setter
    def author(self, value: str | None) -> None:
        if value is None:
            self._meta_data.pop("author", None)
        else:
            self._meta_data["author"] = str(value)

    @property
    def pages(self) -> list[str]:
        """Book pages."""
        return list(self._meta_data.get("pages", []))

    @pages.setter
    def pages(self, value: list[str]) -> None:
        self._meta_data["pages"] = list(value)

    def add_page(self, page: str) -> None:
        """Add a page to the book."""
        self._meta_data.setdefault("pages", []).append(str(page))

    def set_page(self, index: int, page: str) -> None:
        """Set a page at index."""
        pages = self.pages
        while len(pages) <= index:
            pages.append("")
        pages[index] = page
        self._meta_data["pages"] = pages


class PotionMeta(ItemMeta):
    """Potion item meta - effects and color."""

    @property
    def color(self) -> int | None:
        """Potion color (ARGB)."""
        return self._meta_data.get("color")

    @color.setter
    def color(self, value: int | None) -> None:
        if value is None:
            self._meta_data.pop("color", None)
        else:
            self._meta_data["color"] = int(value)

    @property
    def effects(self) -> list[dict[str, Any]]:
        """Potion effects list."""
        return list(self._meta_data.get("effects", []))

    @effects.setter
    def effects(self, value: list[dict[str, Any]]) -> None:
        self._meta_data["effects"] = list(value)

    def add_effect(self, effect_type: str, amplitude: int = 1, duration: int = 0, ambient: bool = False) -> None:
        """Add a potion effect."""
        self._meta_data.setdefault("effects", []).append({
            "type": str(effect_type),
            "amplitude": int(amplitude),
            "duration": int(duration),
            "ambient": bool(ambient),
        })


class BannerMeta(ItemMeta):
    """Banner item meta - patterns and base color."""

    @property
    def base_color(self) -> str | None:
        """Banner base dye color."""
        return self._meta_data.get("baseColor")

    @base_color.setter
    def base_color(self, value: str | None) -> None:
        if value is None:
            self._meta_data.pop("baseColor", None)
        else:
            self._meta_data["baseColor"] = str(value)

    @property
    def patterns(self) -> list[dict[str, Any]]:
        """Banner patterns."""
        return list(self._meta_data.get("patterns", []))

    @patterns.setter
    def patterns(self, value: list[dict[str, Any]]) -> None:
        self._meta_data["patterns"] = list(value)


class FireworkMeta(ItemMeta):
    """Firework item meta - flight duration and effects."""

    @property
    def flight_duration(self) -> int:
        """Firework flight duration."""
        return int(self._meta_data.get("flightDuration", 0))

    @flight_duration.setter
    def flight_duration(self, value: int) -> None:
        self._meta_data["flightDuration"] = int(value)

    @property
    def effects(self) -> list[dict[str, Any]]:
        """Firework effects."""
        return list(self._meta_data.get("effects", []))

    @effects.setter
    def effects(self, value: list[dict[str, Any]]) -> None:
        self._meta_data["effects"] = list(value)


class MapMeta(ItemMeta):
    """Map item meta - map ID and tracking."""

    @property
    def map_id(self) -> int | None:
        """Map ID."""
        return self._meta_data.get("mapId")

    @map_id.setter
    def map_id(self, value: int | None) -> None:
        if value is None:
            self._meta_data.pop("mapId", None)
        else:
            self._meta_data["mapId"] = int(value)

    @property
    def scaling(self) -> bool:
        """Map scaling."""
        return bool(self._meta_data.get("scaling", False))

    @scaling.setter
    def scaling(self, value: bool) -> None:
        self._meta_data["scaling"] = bool(value)


class ItemMetaFactory:
    """Factory for creating ItemMeta instances based on material type."""

    @classmethod
    def create(cls, material: Material | str) -> ItemMeta:
        """Create an appropriate ItemMeta subclass based on material type."""
        if isinstance(material, str):
            material = Material.from_name(material.upper())

        mat_name = str(material).upper()
        if "SKULL" in mat_name or "PLAYER_HEAD" in mat_name:
            return SkullMeta()
        if "BOOK" in mat_name or "WRITTEN_BOOK" in mat_name:
            return BookMeta()
        if "POTION" in mat_name or "SPLASH" in mat_name or "LINGERING" in mat_name:
            return PotionMeta()
        if "BANNER" in mat_name:
            return BannerMeta()
        if "FIREWORK" in mat_name or "ROCKET" in mat_name:
            return FireworkMeta()

        return MapMeta() if "MAP" in mat_name else ItemMeta()

