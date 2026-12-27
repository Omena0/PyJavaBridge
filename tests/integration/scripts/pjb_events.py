"""Second bridge script: real event handlers for the Node event tests.

Running as an independent bridge instance also proves that a handler raising in
one script does not prevent handlers in another script from running.
"""

from __future__ import annotations

import json
import os
from typing import Any

from bridge import *  # noqa: F401,F403
from bridge import event as register_event

DATA_DIR = os.environ.get("PJB_DATA_DIR", os.path.join(os.getcwd(), "plugins", "PyJavaBridge"))
READY_FILE = os.path.join(DATA_DIR, ".events-ready")


@event(non_blocking=True)
async def player_join(event: Any) -> None:
    """Tell a joining player that the join handler ran."""
    event.player.send_message(f"JOIN-OK:{event.player.name}")


@event(non_blocking=True)
async def player_chat(event: Any) -> None:
    """Reply to chat triggers; raise on a dedicated trigger message."""
    message = str(getattr(event, "message", ""))
    if message.startswith("PJB-RAISE"):
        raise RuntimeError("intentional event handler failure")
    if message.startswith("PJB-CHAT:"):
        event.player.send_message("CHAT-OK:" + message)


@event(non_blocking=True)
async def block_break(event: Any) -> None:
    """Report who broke a block and the block's state when the handler runs."""
    try:
        block = getattr(event, "block", None)
        material = str(getattr(block, "type", None)) if block is not None else "NONE"
        player = str(event.player.name)
        with open(os.path.join(DATA_DIR, "state", "block_break.json"), "w", encoding="utf-8") as handle:
            json.dump({"player": player, "material": material}, handle)
        event.player.send_message(f"BREAK-OK:{player}:{material}")
    except Exception as exc:  # noqa: BLE001 - report handler failure to the harness
        event.player.send_message(f"BREAK-ERR:{type(exc).__name__}:{exc}")


_BLOCK_BREAK_EVENT = "org.bukkit.event.block.BlockBreakEvent"


@event(priority="LOWEST", event_type=_BLOCK_BREAK_EVENT)
async def cancel_bedrock_break(event: Any) -> None:
    """Cancel Bedrock breaks so later listeners can test cancelled filtering."""
    if event.block.type.name == "BEDROCK":
        await event.cancel()


@event(priority="HIGH", ignore_cancelled=True, event_type=_BLOCK_BREAK_EVENT)
async def ignore_cancelled_bedrock_break(event: Any) -> None:
    """This must not run for the Bedrock break cancelled above."""
    if event.block.type.name == "BEDROCK":
        event.player.send_message("IGNORE-CANCELLED-RAN")


@event(priority="MONITOR", event_type=_BLOCK_BREAK_EVENT)
async def observe_cancelled_bedrock_break(event: Any) -> None:
    """Default subscriptions continue to receive already-cancelled events."""
    if event.block.type.name == "BEDROCK":
        event.player.send_message("CANCELLED-OBSERVED")


@command("Disable the join event handler", name="pjbunregister")
async def pjbunregister(event: Any) -> None:
    """Unregister the join handler through its public decorator handle."""
    player_join.unregister()
    event.player.send_message("UNREGISTER-OK")


@command("Re-enable the join event handler", name="pjbreregister")
async def pjbreregister(evt: Any) -> None:
    """Re-register the join handler via the public event decorator."""
    register_event(player_join)
    evt.player.send_message("REREGISTER-OK")


os.makedirs(os.path.join(DATA_DIR, "state"), exist_ok=True)
with open(READY_FILE, "w", encoding="utf-8") as handle:
    json.dump({"ready": True}, handle)
