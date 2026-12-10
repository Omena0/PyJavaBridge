from typing import Any, Optional

from bridge.wrappers._core import ProxyBase
class Dimension(ProxyBase):
    """Dimension wrapper."""
    def __init__(self, name: Optional[str] = None, **kwargs: Any) -> None:
        """Initialise a new Dimension."""
        if name is not None and "fields" not in kwargs and "handle" not in kwargs:
            fields = {"name": name}
            super().__init__(fields=fields)
        else:
            super().__init__(**kwargs)

    @property
    def name(self) -> Optional[str]:
        """The name value."""
        return self.fields.get("name")

