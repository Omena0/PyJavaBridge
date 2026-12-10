from typing import Any, Dict, List, Optional

from bridge.wrappers._core import ProxyBase
class Vector(ProxyBase):
    """Basic Vec3."""
    def __init__(self, x: float = 0.0, y: float = 0.0, z: float = 0.0, handle: Optional[int] = None, type_name: Optional[str] = None, fields: Optional[Dict[str, Any]] = None, target: Optional[str] = None) -> None:
        """Initialise a new Vector."""
        if handle is None and fields is None:
            fields = {"x": float(x), "y": float(y), "z": float(z)}
            super().__init__(handle=None, type_name=type_name, fields=fields, target=target)
        else:
            super().__init__(handle=handle, type_name=type_name, fields=fields, target=target)

    @property
    def x(self) -> float:
        """The x value."""
        return self.fields.get("x", 0.0)

    @property
    def y(self) -> float:
        """The y value."""
        return self.fields.get("y", 0.0)

    @property
    def z(self) -> float:
        """The z value."""
        return self.fields.get("z", 0.0)

    def __add__(self, other: Any) -> Any:
        """Add two values."""
        if isinstance(other, Vector):
            return Vector(self.x + other.x, self.y + other.y, self.z + other.z)

        if isinstance(other, (list, tuple)) and len(other) == 3:
            return Vector(self.x + other[0], self.y + other[1], self.z + other[2])

        return NotImplemented

    def __sub__(self, other: Any) -> Any:
        """Subtract two values."""
        if isinstance(other, Vector):
            return Vector(self.x - other.x, self.y - other.y, self.z - other.z)

        if isinstance(other, (list, tuple)) and len(other) == 3:
            return Vector(self.x - other[0], self.y - other[1], self.z - other[2])

        return NotImplemented

    def __mul__(self, other: Any) -> Any:
        """Multiply two values."""
        if isinstance(other, (int, float)):
            return Vector(self.x * other, self.y * other, self.z * other)

        if isinstance(other, Vector):
            return Vector(self.x * other.x, self.y * other.y, self.z * other.z)

        if isinstance(other, (list, tuple)) and len(other) == 3:
            return Vector(self.x * other[0], self.y * other[1], self.z * other[2])

        return NotImplemented

    def __rmul__(self, other: Any) -> Any:
        """Right-multiply the vector by a scalar."""
        return self.__mul__(other)

