"""Functional cases for display, schematic, and dialog extensions."""

from __future__ import annotations

import os
from typing import Any, Dict

from .registry import case

_KEPT: Dict[str, Any] = {}


@case("ext_image_display")
async def ext_image_display(event: Any, data: Dict[str, Any]) -> Any:
    """Spawn a pixel-art ImageDisplay and keep it for observation."""
    from bridge import Location, server
    from bridge.extensions.image_display import ImageDisplay

    w = await server.world("world")
    loc = Location(float(data["x"]), float(data["y"]), float(data["z"]), world=w)
    pixels = [(255, 0, 0, 255)] * 4
    display = ImageDisplay(loc, (2, 2, pixels), pixel_size=0.5)
    _KEPT["image"] = display
    return {"entities": len(display._entities)}


@case("ext_image_display_remove")
async def ext_image_display_remove(event: Any, data: Dict[str, Any]) -> Any:
    """Remove the kept ImageDisplay."""
    from bridge import server

    display = _KEPT.pop("image", None)
    if display is not None:
        display.remove()
    await server.after(2)
    return {"removed": True}


@case("ext_mesh_display")
async def ext_mesh_display(event: Any, data: Dict[str, Any]) -> Any:
    """Spawn a small triangle MeshDisplay and keep it for observation."""
    from bridge import Location, server
    from bridge.extensions.mesh_display import MeshDisplay

    w = await server.world("world")
    loc = Location(float(data["x"]), float(data["y"]), float(data["z"]), world=w)
    mesh = MeshDisplay(
        loc,
        [(0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0)],
        [(0, 1, 2)],
        face_colors=[(0, 255, 0, 255)],
        pixel_size=0.5,
    )
    _KEPT["mesh"] = mesh
    return {"entities": len(mesh._entities)}


@case("ext_mesh_display_remove")
async def ext_mesh_display_remove(event: Any, data: Dict[str, Any]) -> Any:
    """Remove the kept MeshDisplay."""
    from bridge import server

    mesh = _KEPT.pop("mesh", None)
    if mesh is not None:
        mesh.remove()
    await server.after(2)
    return {"removed": True}


@case("ext_leaderboard")
async def ext_leaderboard(event: Any, data: Dict[str, Any]) -> Any:
    """Create and start a leaderboard hologram; keep it for observation."""
    from bridge import Location, server
    from bridge.extensions.leaderboard import Leaderboard

    w = await server.world("world")
    loc = Location(float(data["x"]), float(data["y"]), float(data["z"]), world=w)
    board = Leaderboard(loc, title="Probe Top", get_metric=lambda p: p.health,
                        update_interval=10, max_entries=2)
    board.start()
    _KEPT["leaderboard"] = board
    await server.after(5)
    return {"title": board.title}


@case("ext_leaderboard_stop")
async def ext_leaderboard_stop(event: Any, data: Dict[str, Any]) -> Any:
    """Stop the kept leaderboard."""
    from bridge import server

    board = _KEPT.pop("leaderboard", None)
    if board is not None:
        board.stop()
    await server.after(2)
    return {"stopped": True}


_SCHEMATIC = """width: 2
height: 1
depth: 2
A: stone
B: gold_block
---
AABB
"""


@case("ext_schematic")
async def ext_schematic(event: Any, data: Dict[str, Any]) -> Any:
    """Load a real .bschem file, paste it, and report the result."""
    from bridge import server
    from bridge.extensions.schematic import PlacedSchematic, Schematic

    data_dir = os.environ.get("PJB_DATA_DIR", os.path.join(os.getcwd(), "plugins", "PyJavaBridge"))
    folder = os.path.join(data_dir, "schematics")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, "probe.bschem")
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(_SCHEMATIC)

    schematic = Schematic.load(path)
    origin = (int(data["x"]), int(data["y"]), int(data["z"]))
    placed = PlacedSchematic(schematic, origin, "world")
    w = await server.world("world")
    await placed.paste(w)
    await server.after(2)
    _KEPT["schematic"] = (placed, w)
    return {
        "path": path,
        "width": schematic.width,
        "height": schematic.height,
        "depth": schematic.depth,
        "blocks": schematic.blocks,
        "aabb": placed.aabb,
    }


@case("ext_schematic_restore")
async def ext_schematic_restore(event: Any, data: Dict[str, Any]) -> Any:
    """Restore the pasted schematic."""
    from bridge import server

    entry = _KEPT.pop("schematic", None)
    if entry is not None:
        placed, w = entry
        await placed.restore(w)
    await server.after(2)
    return {"restored": True}


@case("ext_dialog_start")
async def ext_dialog_start(event: Any, data: Dict[str, Any]) -> Any:
    """Start a branching dialog for a real player."""
    from bridge.extensions.dialog import Dialog, DialogEntry

    bye = DialogEntry("Bob", "Bye", delay=0.2)
    hello = DialogEntry("Bob", "Hello", [
        ("Yes", bye),
        ("No", lambda p: p.send_message("DIALOG-NO")),
    ], delay=5.0)
    dialog = Dialog(hello)
    dialog.start(event.player)
    _KEPT["dialog"] = dialog
    return {"active": dialog.is_active(event.player)}


@case("ext_dialog_status")
async def ext_dialog_status(event: Any, data: Dict[str, Any]) -> Any:
    """Report dialog activity."""
    from bridge import server

    dialog = _KEPT.get("dialog")
    await server.after(12)
    active = dialog.is_active(event.player) if dialog else False
    return {"active": active}


_DUNGEON_SCHEMATIC = """width: 2
height: 1
depth: 2
type: probe
A: stone
B: gold_block
---
AABB
"""


@case("ext_dungeon")
async def ext_dungeon(event: Any, data: Dict[str, Any]) -> Any:
    """Build/load a .droom file, create a real dungeon instance, and clear it."""
    from bridge import server
    from bridge.extensions.dungeon import Dungeon, RoomTemplate
    from bridge.extensions.schematic import Schematic

    data_dir = os.environ.get("PJB_DATA_DIR", os.path.join(os.getcwd(), "plugins", "PyJavaBridge"))
    rooms_dir = os.path.join(data_dir, "rooms_probe")
    os.makedirs(rooms_dir, exist_ok=True)
    schem_path = os.path.join(data_dir, "probe_room.bschem")
    with open(schem_path, "w", encoding="utf-8") as handle:
        handle.write(_DUNGEON_SCHEMATIC)

    schematic = Schematic.load(schem_path)
    template = RoomTemplate.from_schematic(schematic)
    droom_path = os.path.join(rooms_dir, "probe_room.droom")
    with open(droom_path, "w", encoding="utf-8") as handle:
        handle.write(template.to_droom())

    dungeon = Dungeon(str(data["name"]), rooms_dir, room_count=1)
    origin = (int(data["x"]), int(data["y"]), int(data["z"]))
    instance = await dungeon.create_instance([event.player], origin)
    before = {"progress": instance.progress, "complete": instance.is_complete}
    instance.rooms[0].mark_cleared()
    await server.after(5)
    return {
        "templates": len(dungeon.templates),
        "template_type": dungeon.templates[0].type if dungeon.templates else None,
        "droom_path": droom_path,
        "rooms": len(instance.rooms),
        "origin": instance.rooms[0].origin if instance.rooms else None,
        "blocks": template.blocks,
        "before": before,
        "after": {"progress": instance.progress, "complete": instance.is_complete},
        "instance_rooms": len(instance.rooms),
    }
