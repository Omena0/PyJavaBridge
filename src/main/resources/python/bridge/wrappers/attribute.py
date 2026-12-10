from __future__ import annotations

from typing import TYPE_CHECKING, Any

from bridge.wrappers._core import ProxyBase
from bridge.types import AttributeType

if TYPE_CHECKING:
    from bridge import *

class Attribute(ProxyBase):
    """Attribute instance for a living entity."""
    @classmethod
    def apply(cls, player: Player, attribute_type: AttributeType | str, base_value: float) -> Any:
        """Apply the effect."""
        if isinstance(attribute_type, str):
            attribute_type = AttributeType.from_name(attribute_type.upper())

        attr = player._call_sync("getAttribute", attribute_type)
        if attr is None:
            return None

        attr.base_value = base_value
        return None

    @property
    def attribute_type(self) -> Any:
        """The attribute type value."""
        return self._call_sync("getAttribute")

    @property
    def value(self) -> Any:
        """The value value."""
        return self._call_sync("getValue")

    @property
    def base_value(self) -> Any:
        """The base value value."""
        return self._call_sync("getBaseValue")

    @base_value.setter
    def base_value(self, value: float) -> None:
        """Set the base value value."""
        self._call_sync("setBaseValue", value)

