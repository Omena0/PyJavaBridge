from __future__ import annotations

from typing import TYPE_CHECKING, Any, Dict, List, Optional

from bridge.wrappers._core import ProxyBase
from bridge.types import Material
from bridge.errors import BridgeError

if TYPE_CHECKING:
    from bridge import *
class Inventory(ProxyBase):
    """Inventory. Can belong to an entity or block entity, or exist as a standalone open inventory screen."""
    def __init__(self, size: int = 9, title: str = "", contents: Optional[List[Item]] = None, handle: Optional[int] = None, type_name: Optional[str] = None, fields: Optional[Dict[str, Any]] = None, target: Optional[str] = None, ref_type: Optional[str] = None, ref_id: Optional[str] = None) -> None:
        """Initialise a new Inventory."""
        if handle is None and fields is None and ref_type is None and ref_id is None:
            fields = {"size": int(size), "title": str(title)}
            if contents is not None:
                fields["contents"] = list(contents)

            super().__init__(handle=None, type_name=type_name, fields=fields, target=target)
        elif handle is None and ref_type is not None and ref_id is not None:
            super().__init__(handle=None, type_name=type_name, fields=fields, target="ref", ref_type=ref_type, ref_id=ref_id)
        else:
            super().__init__(handle=handle, type_name=type_name, fields=fields, target=target)

    def open(self, player: "Player") -> Any:
        """Open the inventory."""
        return player._call("openInventory", self)

    def add_item(self, item: Item) -> Any:
        """Add a item."""
        if self._handle is None:
            contents = list(self.fields.get("contents") or [])
            size = int(self.fields.get("size") or len(contents) or 0)
            if size <= 0:
                size = len(contents) or 9

            while len(contents) < size:
                contents.append(None)

            for idx, slot in enumerate(contents):
                if slot is None:
                    contents[idx] = item
                    self.fields["contents"] = contents
                    return None

            contents.append(item)
            self.fields["contents"] = contents
            return None

        return self._call("addItem", item)

    def remove_item(self, item: Item) -> Any:
        """Remove a item."""
        if self._handle is None and self._target != "ref":
            contents = list(self.fields.get("contents") or [])
            for idx, slot in enumerate(contents):
                if slot == item:
                    contents[idx] = None
                    break

            self.fields["contents"] = contents
            return None

        return self._call("removeItem", item)

    def clear(self) -> Any:
        """Clear all items from the inventory."""
        if self._handle is None:
            self.fields["contents"] = []
            return None

        return self._call("clear")

    def close(self, player: Optional["Player"] = None) -> Any:
        """Close the inventory."""
        if player is not None:
            return player._call("closeInventory")

        return self._call("close")

    @property
    def first_empty(self) -> Any:
        """The first empty value."""
        if self._handle is None:
            contents = list(self.fields.get("contents") or [])
            size = int(self.fields.get("size") or len(contents) or 0)
            if size <= 0:
                size = len(contents) or 9

            while len(contents) < size:
                contents.append(None)

            for idx, slot in enumerate(contents):
                if slot is None:
                    return idx

            return -1

        return self._call_sync("firstEmpty")

    def __getitem__(self, slot: int) -> Any:
        """Return the item in a slot, or ``None`` when the slot is empty or out of range."""
        if slot < 0:
            raise BridgeError(f"Slot out of range: {slot}")
        if self._handle is None:
            contents = list(self.fields.get("contents") or [])
            return contents[slot] if slot < len(contents) else None
        return self._call_sync("getItem", slot)

    def __setitem__(self, slot: int, item: Any) -> None:
        """Put an item in a slot. Acknowledged: the slot holds the item when this returns."""
        if slot < 0:
            raise BridgeError(f"Slot out of range: {slot}")
        if self._handle is None:
            contents = list(self.fields.get("contents") or [])
            while len(contents) <= slot:
                contents.append(None)
            contents[slot] = item
            self.fields["contents"] = contents
            return
        self._call_sync("setItem", slot, item)



    def contains(self, material: Material, amount: int = 1) -> Any:
        """Check if something is contained."""
        if self._handle is None:
            contents = list(self.fields.get("contents") or [])
            count = 0
            for item in contents:
                if item is None:
                    continue

                try:
                    if item.type == material:
                        count += getattr(item, "amount", 1)
                except Exception:
                    pass

            return count >= amount

        return self._call("contains", material, amount)

    @property
    def size(self) -> Any:
        """The size value."""
        if self._handle is None:
            return int(self.fields.get("size") or 0)

        return self._call_sync("getSize")

    @property
    def contents(self) -> Any:
        """The contents value."""
        if self._handle is None:
            return self.fields.get("contents") or []

        return self._call_sync("getContents")

    @property
    def title(self) -> Any:
        """The title value."""
        return self._call_sync("getTitle")

    @property
    def holder(self) -> Any:
        """The holder value."""
        return self._call_sync("getHolder")

    @property
    def viewers(self) -> list:
        """The viewers value."""
        return self._call_sync("getViewers")

    @property
    def type(self) -> Any:
        """The type value."""
        return self._call_sync("getType")



    def __iter__(self) -> Any:
        """Iterate over items."""
        contents = self.contents
        if contents:
            yield from contents

    def __len__(self) -> int:
        """Return the length."""
        return self.size

    async def __aenter__(self) -> Any:
        """Enter the async context and acquire the reflect proxy."""
        return self

    async def __aexit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        """Exit the async context."""
        await self.update()

