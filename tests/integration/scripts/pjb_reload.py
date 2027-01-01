"""Reload fixture: one command and one chat listener."""
from bridge import *


@command("reload fixture command", name="pjbreloadcmd")
async def reload_cmd(event):
    event.player.send_message("RELOAD-CMD-OK")


ticks = 0


@on_tick
def count_ticks(event):
    global ticks
    ticks += 1


@event
async def player_chat(event):
    if event.message == "RELOAD-TICKS":
        event.player.send_message(f"RELOAD-TICKS={ticks}")
    if event.message == "RELOAD-CANCEL":
        count_ticks.cancel()
        event.player.send_message("RELOAD-CANCELLED")
    if event.message == "RELOAD-START":
        count_ticks.start()
        event.player.send_message("RELOAD-STARTED")
    if event.message == "RELOAD-CHAT":
        event.player.send_message("RELOAD-CHAT-OK")
