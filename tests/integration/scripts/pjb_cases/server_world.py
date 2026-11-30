from __future__ import annotations

from typing import Any, Dict

from .registry import case


@case("server_metadata_broadcast")
async def server_metadata_broadcast(event: Any, data: Dict[str, Any]) -> Any:
    from bridge import server

    players = sorted(str(player.name) for player in server.players)
    worlds = sorted(str(world.name) for world in server.worlds)
    token = str(data["token"])
    await server.broadcast(token)
    return {
        "version": str(server.version),
        "motd": str(server.motd),
        "max_players": int(server.max_players),
        "players": players,
        "worlds": worlds,
        "broadcast": token,
    }
