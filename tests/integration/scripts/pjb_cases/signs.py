from __future__ import annotations

from typing import Any, Dict

from .registry import case, world


@case("world_sign_write")
async def world_sign_write(event: Any, data: Dict[str, Any]) -> Any:
    """Write both sides of a sign through the public Block API."""
    x, y, z = int(data["x"]), int(data["y"]), int(data["z"])
    w = await world(data)
    block = await w.block_at(x, y, z)
    if "SIGN" not in str(block.type):
        raise RuntimeError(f"expected sign at {x},{y},{z}, got {block.type}")
    front = [str(line) for line in data["front"]]
    back = [str(line) for line in data["back"]]
    for index, line in enumerate(front):
        await block.set_sign_line(index, line)
    for index, line in enumerate(back):
        await block.set_sign_back_line(index, line)
    return {
        "front": block.sign_lines,
        "back": block.sign_back_lines,
    }
