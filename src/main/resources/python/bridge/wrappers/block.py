from __future__ import annotations

from bridge.wrappers._core import *
from bridge.wrappers.inventory import Inventory
from bridge.wrappers.item import Item
from bridge.wrappers.location import Location
from bridge.types import Material, Biome
from bridge.errors import BridgeError
from typing import Any, Dict, Optional, TYPE_CHECKING, Union

if TYPE_CHECKING:
    from bridge.wrappers.world import World

def _get_Location():
    from bridge.wrappers.location import Location
    return Location

def _get_World():
    from bridge.wrappers.world import World
    return World

class Block(ProxyBase):
    """Block in the world."""
    @classmethod
    def create(cls, location: Location, material: Material | str) -> Any:
        """Create a new instance."""
        world = location.world
        if isinstance(world, str):
            world = _get_World()(name=world)

        if world is None:
            raise BridgeError("Location must have a world to create a block")

        block = Block(world=world, x=int(location.x), y=int(location.y), z=int(location.z), material=material)
        block.set_type(material)
        return block

    def __init__(self, world: Optional[Union["World", str]] = None, x: Optional[int] = None, y: Optional[int] = None, z: Optional[int] = None, material: Optional[Material | str] = None, handle: Optional[int] = None, type_name: Optional[str] = None, fields: Optional[Dict[str, Any]] = None, target: Optional[str] = None) -> None:
        """Initialise a new Block."""
        if handle is None and fields is None and world is not None and x is not None and y is not None and z is not None:
            if isinstance(world, str):
                world = _get_World()(name=world)
                world_name = world.fields.get("name")
            else:
                world_name = world.fields.get("name")

            fields = {"x": int(x), "y": int(y), "z": int(z), "world": world}
            if material is not None:
                if isinstance(material, str):
                    material = Material.from_name(material.upper())

                fields["type"] = material

            ref_id = f"{world_name}:{int(x)}:{int(y)}:{int(z)}" if world_name is not None else None
            super().__init__(handle=None, type_name=type_name, fields=fields, target="ref", ref_type="block", ref_id=ref_id)
        else:
            super().__init__(handle=handle, type_name=type_name, fields=fields, target=target)

    def break_naturally(self) -> Any:
        """Break the block as if mined by a player."""
        return self._call("breakNaturally")

    @property
    def is_solid(self) -> Any:
        """The is solid value."""
        return self._call_sync("isSolid")

    @property
    def data(self) -> Any:
        """The data value."""
        return self._call_sync("getBlockData")

    @data.setter
    def data(self, data: Any) -> None:
        """Set the data value."""
        self._call_sync("setBlockData", data)

    @property
    def light_level(self) -> Any:
        """The light level value."""
        return self._call_sync("getLightLevel")

    @property
    def biome(self) -> Any:
        """The biome value."""
        return self._call_sync("getBiome")

    @biome.setter
    def biome(self, biome: Biome) -> None:
        """Set the biome value."""
        self._call_sync("setBiome", biome)

    @property
    def inventory(self) -> Any:
        """The inventory value."""
        return self._call_sync("getInventory")

    @property
    def is_container(self) -> bool:
        """The is container value."""
        return self._call_sync("isContainer")

    @property
    def state_type(self) -> str:
        """The state type value."""
        return self._call_sync("getStateType")

    @property
    def sign_lines(self) -> list:
        """The sign lines value."""
        return self._call_sync("getSignLines")

    @sign_lines.setter
    def sign_lines(self, lines: list) -> None:
        """Set the sign lines value."""
        self._call_sync("setSignLines", lines)

    @property
    def sign_back_lines(self) -> list:
        """The sign back lines value."""
        return self._call_sync("getSignBackLines")

    @sign_back_lines.setter
    def sign_back_lines(self, lines: list) -> None:
        """Set the sign back lines value."""
        self._call_sync("setSignBackLines", lines)

    def set_sign_line(self, index: int, text: str) -> Any:
        """Set the sign line."""
        return self._call("setSignLine", index, text)

    def set_sign_back_line(self, index: int, text: str) -> Any:
        """Set the sign back line."""
        return self._call("setSignBackLine", index, text)

    @property
    def is_sign_glowing(self) -> bool:
        """The is sign glowing value."""
        return self._call_sync("isSignGlowing")

    @is_sign_glowing.setter
    def is_sign_glowing(self, glowing: bool) -> None:
        """Set the is sign glowing value."""
        self._call_sync("setSignGlowing", glowing)

    @property
    def furnace_burn_time(self) -> int:
        """The furnace burn time value."""
        return self._call_sync("getFurnaceBurnTime")

    @furnace_burn_time.setter
    def furnace_burn_time(self, ticks: int) -> None:
        """Set the furnace burn time value."""
        self._call_sync("setFurnaceBurnTime", ticks)

    @property
    def furnace_cook_time(self) -> int:
        """The furnace cook time value."""
        return self._call_sync("getFurnaceCookTime")

    @furnace_cook_time.setter
    def furnace_cook_time(self, ticks: int) -> None:
        """Set the furnace cook time value."""
        self._call_sync("setFurnaceCookTime", ticks)

    @property
    def furnace_cook_time_total(self) -> int:
        """The furnace cook time total value."""
        return self._call_sync("getFurnaceCookTimeTotal")

    @property
    def x(self) -> int:
        """The x value."""
        return self.fields.get("x", 0)

    @property
    def y(self) -> int:
        """The y value."""
        return self.fields.get("y", 0)

    @property
    def z(self) -> int:
        """The z value."""
        return self.fields.get("z", 0)

    @property
    def location(self) -> Any:
        """The location value."""
        return _get_Location()(self.x, self.y, self.z, self.world)

    @property
    def type(self) -> Any:
        """The type value."""
        return self._call_sync("getType")

    @type.setter
    def type(self, material: Material | str) -> None:
        """Set the block's material synchronously; the value is applied before the next line runs."""
        self._call_sync("setType", material)

    @property
    def world(self) -> Any:
        """The world value."""
        return self.fields.get("world")

    @property
    def hardness(self) -> float:
        """The hardness value."""
        return self._call_sync("getHardness")

    @property
    def blast_resistance(self) -> float:
        """The blast resistance value."""
        return self._call_sync("getBlastResistance")

    @property
    def is_passable(self) -> bool:
        """The is passable value."""
        return self._call_sync("isPassable")

    @property
    def is_liquid(self) -> bool:
        """The is liquid value."""
        return self._call_sync("isLiquid")

    def get_drops(self, tool: Item | None = None) -> list:
        """Return the items this block would drop."""
        if tool is not None:
            return self._call_sync("getDrops", tool)

        return self._call_sync("getDrops")

    @property
    def drops(self) -> list:
        """The drops value."""
        return self.get_drops()

    # --- PersistentDataContainer ---
    def get_persistent_data(self) -> dict:
        """Access the persistent data container."""
        return self._call_sync("getBlockPDC")

    def set_persistent_data(self, key: str, value: str) -> Any:
        """Set the persistent data."""
        return self._call("setBlockPDC", key, value)

    def remove_persistent_data(self, key: str) -> Any:
        """Remove a persistent data."""
        return self._call("removeBlockPDC", key)

# ── Block Data & State ──────────────────────────────────────────────────


class BlockData:
    """Block data representation (material + state).

    Mirrors Bukkit's BlockData - a material plus block-state values.
    """

    __slots__ = ("material", "data")

    def __init__(self, material: Material | str, data: dict[str, Any] | None = None) -> None:
        """Create block data.

        Args:
            material: The block material.
            data: Optional block-state key/value pairs.
        """
        if isinstance(material, str):
            material = Material.from_name(material.upper())
        self.material = material
        self.data = dict(data or {})

    def __repr__(self) -> str:
        return f"BlockData({self.material}, {self.data})"

    def __eq__(self, other: object) -> bool:
        if isinstance(other, BlockData):
            return self.material == other.material and self.data == other.data
        return NotImplemented


class BlockState:
    """Generic block-state wrapper for server-side block state manipulation.

    Provides typed access to block state properties and supports
    specialized subtypes (Chest, Furnace, Hopper, Sign, etc.).
    """

    __slots__ = ("_block", "_block_data")

    def __init__(self, block: Block) -> None:
        """Wrap an existing Block.

        Args:
            block: The Block wrapper whose state to manage.
        """
        self._block = block
        self._block_data: dict[str, Any] = {}

    @property
    def block(self) -> Block:
        """The underlying Block wrapper."""
        return self._block

    @property
    def type(self) -> Material:
        """The block material."""
        return self._block.type

    @property
    def location(self) -> Location:
        """The block location."""
        return self._block.location

    @property
    def world(self) -> "World":
        """The block world."""
        return self._block.world

    def get(self, key: str) -> Any:
        """Get a block state value by key."""
        return self._block_data.get(key)

    def set(self, key: str, value: Any) -> None:
        """Set a block state value by key."""
        self._block_data[key] = value

    def remove(self, key: str) -> None:
        """Remove a block state value by key."""
        self._block_data.pop(key, None)

    def keys(self) -> list[str]:
        """Return all block state keys."""
        return list(self._block_data.keys())

    def apply(self) -> None:
        """Apply pending block-state changes to the server."""
        if self._block_data:
            self._block._call("setBlockData", self._block_data)

    @classmethod
    def from_block(cls, block: Block) -> BlockState:
        """Create a BlockState from an existing Block wrapper."""
        return cls(block)


class ChestState(BlockState):
    """Chest block state - inventory size and contents."""

    @property
    def inventory(self) -> Inventory:
        """The chest inventory."""
        return self._block.inventory

    @property
    def is_locked(self) -> bool:
        """Whether the chest is locked."""
        return bool(self._block_data.get("locked", False))

    @is_locked.setter
    def is_locked(self, value: bool) -> None:
        self._block_data["locked"] = value


class FurnaceState(BlockState):
    """Furnace block state - burn time, cook time, fuel."""

    @property
    def burn_time(self) -> int:
        """Furnace burn time remaining."""
        return int(self._block_data.get("burnTime", 0))

    @burn_time.setter
    def burn_time(self, value: int) -> None:
        self._block_data["burnTime"] = value

    @property
    def cook_time(self) -> int:
        """Furnace cook time."""
        return int(self._block_data.get("cookTime", 0))

    @cook_time.setter
    def cook_time(self, value: int) -> None:
        self._block_data["cookTime"] = value

    @property
    def cook_time_total(self) -> int:
        """Total cook time for current item."""
        return int(self._block_data.get("cookTimeTotal", 0))

    @cook_time_total.setter
    def cook_time_total(self, value: int) -> None:
        self._block_data["cookTimeTotal"] = value

    @property
    def is_burning(self) -> bool:
        """Whether the furnace is currently burning."""
        return bool(self._block_data.get("burning", False))

    @is_burning.setter
    def is_burning(self, value: bool) -> None:
        self._block_data["burning"] = value


class HopperState(BlockState):
    """Hopper block state - transfer delay."""

    @property
    def transfer_delay(self) -> int:
        """Hopper transfer delay in ticks."""
        return int(self._block_data.get("transferDelay", 0))

    @transfer_delay.setter
    def transfer_delay(self, value: int) -> None:
        self._block_data["transferDelay"] = value


class SignState(BlockState):
    """Sign block state - text lines."""

    @property
    def lines(self) -> list[str]:
        """Sign text lines."""
        return list(self._block_data.get("lines", ["", "", "", ""]))

    @lines.setter
    def lines(self, value: list[str]) -> None:
        self._block_data["lines"] = list(value)[:4]

    def set_line(self, index: int, text: str) -> None:
        """Set a sign line by index (0-3)."""
        lines = self.lines
        while len(lines) <= index:
            lines.append("")
        lines[index] = text
        self._block_data["lines"] = lines


class SignBackState(SignState):
    """Sign back-side state."""

    @property
    def lines(self) -> list[str]:
        """Sign back text lines."""
        return list(self._block_data.get("backLines", ["", "", "", ""]))

    @lines.setter
    def lines(self, value: list[str]) -> None:
        self._block_data["backLines"] = list(value)[:4]

    def set_line(self, index: int, text: str) -> None:
        """Set a back sign line by index (0-3)."""
        lines = self.lines
        while len(lines) <= index:
            lines.append("")
        lines[index] = text
        self._block_data["backLines"] = lines


class BlockSnapshot:
    """Capture and restore a region of blocks.

    Example::
        snap = BlockSnapshot.capture(world, 0, 60, 0, 10, 70, 10)
        # ... modify blocks ...
        await snap.restore()  # restore original blocks
    """

    def __init__(self, world: "World", blocks: list[dict]) -> None:
        """Initialise a new BlockSnapshot."""
        self._world = world
        self._blocks = blocks

    @classmethod
    def capture(cls, world: "World", x1: int, y1: int, z1: int, x2: int, y2: int, z2: int) -> BlockSnapshot:
        """Capture and return the current scoreboard state."""
        blocks = []
        for x in range(min(x1, x2), max(x1, x2) + 1):
            for y in range(min(y1, y2), max(y1, y2) + 1):
                for z in range(min(z1, z2), max(z1, z2) + 1):
                    block = Block(world=world, x=x, y=y, z=z)
                    blocks.append({"x": x, "y": y, "z": z, "type": block.type})

        return cls(world, blocks)

    async def restore(self, blocks_per_tick: int = 256) -> None:
        """Restore captured blocks, spread across ticks."""
        from bridge import server
        for i in range(0, len(self._blocks), blocks_per_tick):
            batch = self._blocks[i:i + blocks_per_tick]
            for data in batch:
                block = Block(world=self._world, x=data["x"], y=data["y"], z=data["z"])
                block.set_type(data["type"])

            if i + blocks_per_tick < len(self._blocks):
                await server.after(1)

    @property
    def blocks(self) -> list[dict]:
        """The blocks value."""
        return list(self._blocks)

    def __len__(self) -> int:
        """Return the length."""
        return len(self._blocks)

