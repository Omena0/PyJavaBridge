from __future__ import annotations

from typing import Any, Dict

from .registry import case

_BOARDS: Dict[str, Dict[str, Any]] = {}


@case("scoreboard_create")
async def scoreboard_create(event: Any, data: Dict[str, Any]) -> Any:
    from bridge import Scoreboard, server

    token = str(data["token"])
    board = Scoreboard.create()
    objective = await board.register_objective("pjb_score", "dummy", "PJB Scoreboard")
    objective.display_slot = "SIDEBAR"
    score = await objective.get_score("PJB_ENTRY")

    team = await board.register_team("pjb_team")
    await team.set_prefix("[PJB] ")
    await event.player.set_scoreboard(board)
    await score.setScore(int(data.get("score", 17)))
    await team.add_entry(str(event.player.name))
    await server.after(2)

    _BOARDS[token] = {
        "board": board,
        "objective": objective,
        "score": score,
        "team": team,
    }
    return {"objective": objective.name, "score": int(await score.getScore()), "team": "pjb_team"}


@case("scoreboard_update")
async def scoreboard_update(event: Any, data: Dict[str, Any]) -> Any:
    from bridge import server

    stored = _BOARDS[str(data["token"])]
    await stored["score"].setScore(int(data["score"]))
    await server.after(2)
    return {"score": int(await stored["score"].getScore())}


@case("scoreboard_cleanup")
async def scoreboard_cleanup(event: Any, data: Dict[str, Any]) -> Any:
    from bridge import server

    stored = _BOARDS.pop(str(data["token"]))
    await stored["objective"].unregister()
    await stored["team"].unregister()
    main = await server.scoreboard_manager.getMainScoreboard()
    await event.player.set_scoreboard(main)
    await server.after(2)
    return {"removed": True}
