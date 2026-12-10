from __future__ import annotations

from typing import TYPE_CHECKING, Any, Dict, List, Optional

from bridge.wrappers._core import ProxyBase

if TYPE_CHECKING:
    from bridge import *
class Location(ProxyBase):
    """Location in a world with yaw and pitch."""
    def __init__(self, x: float = 0.0, y: float = 0.0, z: float = 0.0, world: Optional["World"] | str = None, yaw: float = 0.0, pitch: float = 0.0, handle: Optional[int] = None, type_name: Optional[str] = None, fields: Optional[Dict[str, Any]] = None, target: Optional[str] = None) -> None:
        """Initialise a new Location."""
        if handle is None and fields is None and target is None:
            if isinstance(world, str):
                from bridge.wrappers.world import World
                world = World(name=world)

            fields = {"x": float(x), "y": float(y), "z": float(z), "yaw": float(yaw), "pitch": float(pitch)}
            if world is not None:
                fields["world"] = world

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

    @property
    def yaw(self) -> float:
        """The yaw value."""
        return self.fields.get("yaw", 0.0)

    @property
    def pitch(self) -> float:
        """The pitch value."""
        return self.fields.get("pitch", 0.0)

    @property
    def world(self) -> Any:
        """The world value."""
        return self.fields.get("world")

    def add(self, x: float, y: float, z: float) -> Location:
        """Add another vector or scalar to this vector."""
        return Location(self.x + x, self.y + y, self.z + z, self.world, self.yaw, self.pitch)

    def clone(self) -> Location:
        """Create a copy."""
        return Location(self.x, self.y, self.z, self.world, self.yaw, self.pitch)

    def distance(self, other: Location) -> float:
        """Return the distance to another vector."""
        dx = self.x - other.x
        dy = self.y - other.y
        dz = self.z - other.z
        return (dx * dx + dy * dy + dz * dz) ** 0.5

    def distance_squared(self, other: Location) -> float:
        """Return the squared distance to another vector."""
        dx = self.x - other.x
        dy = self.y - other.y
        dz = self.z - other.z
        return dx * dx + dy * dy + dz * dz

    def __getitem__(self, index: int) -> float:
        """Get an item by key or index."""
        return (self.x, self.y, self.z)[index]

    def __add__(self, other: Any) -> Any:
        """Add two values."""
        if isinstance(other, Location):
            return Location(self.x + other.x, self.y + other.y, self.z + other.z, self.world, self.yaw, self.pitch)

        from bridge.wrappers.vector import Vector
        if isinstance(other, Vector):
            return Location(self.x + other.x, self.y + other.y, self.z + other.z, self.world, self.yaw, self.pitch)

        return NotImplemented

    def __sub__(self, other: Any) -> Any:
        """Subtract two values."""
        from bridge.wrappers.vector import Vector
        if isinstance(other, Location):
            return Location(self.x - other.x, self.y - other.y, self.z - other.z, self.world, self.yaw, self.pitch)

        if isinstance(other, Vector):
            return Location(self.x - other.x, self.y - other.y, self.z - other.z, self.world, self.yaw, self.pitch)

        return NotImplemented

    def __mul__(self, scalar: Any) -> Any:
        """Multiply two values."""
        if isinstance(scalar, (int, float)):
            return Location(self.x * scalar, self.y * scalar, self.z * scalar, self.world, self.yaw, self.pitch)

        return NotImplemented

    def __truediv__(self, scalar: Any) -> Any:
        """Divide the vector by a scalar."""
        if isinstance(scalar, (int, float)):
            return Location(self.x / scalar, self.y / scalar, self.z / scalar, self.world, self.yaw, self.pitch)

        return NotImplemented

    def normalize(self) -> Location:
        """Return a unit vector in the same direction."""
        length = (self.x ** 2 + self.y ** 2 + self.z ** 2) ** 0.5
        if length == 0:
            return self.clone()

        return Location(self.x / length, self.y / length, self.z / length, self.world, self.yaw, self.pitch)

    def midpoint(self, other: Location) -> Location:
        """Return the midpoint between this vector and another."""
        return Location((self.x + other.x) / 2, (self.y + other.y) / 2, (self.z + other.z) / 2, self.world, self.yaw, self.pitch)

    def __iter__(self) -> Any:
        """Iterate over items."""
        yield self.x
        yield self.y
        yield self.z

    def __len__(self) -> int:
        """Return the length."""
        return 3

