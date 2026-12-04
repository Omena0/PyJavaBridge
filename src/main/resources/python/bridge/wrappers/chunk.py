from typing import Any, Dict, List, Optional, TYPE_CHECKING

from bridge.wrappers._core import *

if TYPE_CHECKING:
    from bridge.wrappers.world import World

def _get_World():
    from bridge.wrappers.world import World
    return World

class Chunk(ProxyBase):
    """Chunk of a world (loadable/unloadable)."""
    def __init__(self, world: Optional[World | str] = None, x: Optional[int] = None, z: Optional[int] = None, handle: Optional[int] = None, type_name: Optional[str] = None, fields: Optional[Dict[str, Any]] = None, target: Optional[str] = None) -> None:
        """Initialise a new Chunk."""
        if handle is None and fields is None and world is not None and x is not None and z is not None:
            if isinstance(world, str):
                world = _get_World()(name=world)
                world_name = world.fields.get("name")
            else:
                world_name = world.fields.get("name")

            fields = {"x": int(x), "z": int(z), "world": world}
            ref_id = f"{world_name}:{int(x)}:{int(z)}" if world_name is not None else None
            super().__init__(handle=None, type_name=type_name, fields=fields, target="ref", ref_type="chunk", ref_id=ref_id)
        else:
            super().__init__(handle=handle, type_name=type_name, fields=fields, target=target)

    @property
    def x(self) -> int:
        """The x value."""
        return self.fields.get("x", 0)

    @property
    def z(self) -> int:
        """The z value."""
        return self.fields.get("z", 0)

    @property
    def world(self) -> Any:
        """The world value."""
        return self.fields.get("world")

    def load(self) -> Any:
        """Load the data."""
        return self._call("load")

    def unload(self) -> Any:
        """Unload this chunk from memory."""
        return self._call("unload")

    @property
    def is_loaded(self) -> Any:
        """The is loaded value."""
        return self._call_sync("isLoaded")

